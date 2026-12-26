// Local file transport for the desktop plugin. No request chooses a path or script.
// The only directory in scope is the current user's ~/SP-Agent, with an explicit marker.
async function desktopIO(args) {
const fs = require('fs').promises;
const os = require('os');
const path = require('path');
const folder = path.join(os.homedir(), 'SP-Agent');
const file = name => path.join(folder, name);
const safeFile = async (name, max) => {
  const st = await fs.lstat(file(name));
  return st.isFile() && !st.isSymbolicLink() && st.nlink === 1 && st.size <= max;
};
const read = async name => JSON.parse(await fs.readFile(file(name), 'utf8'));
const nonceShape = /^[a-f0-9]{32}$/;
const [mode, nonce, payload] = args;
try {
  const st = await fs.lstat(folder);
  if (!st.isDirectory() || st.isSymbolicLink()) return {error:'DIRECTORY'};
  if (os.platform() !== 'win32' && (st.uid !== os.userInfo().uid || (st.mode & 0o077)))
    return {error:'PERMISSIONS'};
  const marker = 'kr-sp-agent-v1.json';
  if (!await safeFile(marker, 256) || (await read(marker)).protocol !== 'kr-sp-agent-v1')
    return {error:'SETUP'};
  if (mode === 'take') {
    for (const name of await fs.readdir(folder)) {
      const id = name.slice(4, -5);
      if (!nonceShape.test(id) || name !== 'req-' + id + '.json') continue;
      try {
        if (!await safeFile(name, 16384)) continue;
        const request = await read(name);
        const now = Date.now();
        if (request?.protocol !== 1 || request.nonce !== id || !Number.isSafeInteger(request.expires) ||
            request.expires <= now || request.expires > now + 30000) continue;
        // Claim once, before applying the mutation. Losing a race or a timeout can't replay it.
        await fs.unlink(file(name));
        return {request};
      } catch (err) {
        if (err.code !== 'ENOENT' && !(err instanceof SyntaxError)) return {error:'READ'};
      }
    }
    return {idle:true};
  }
  if (typeof nonce !== 'string' || !nonceShape.test(nonce)) return {error:'NONCE'};
  if (mode === 'probe') {
    const tmp = file('probe-' + nonce + '.tmp');
    await fs.writeFile(tmp, nonce, {flag:'wx',mode:0o600});
    try {
      return (await fs.readFile(tmp,'utf8')) === nonce ? {ready:true} : {error:'VERIFY'};
    } finally {
      await fs.unlink(tmp);
    }
  }
  if (mode === 'send' && payload?.nonce === nonce) {
    const tmp = file('out-' + nonce + '.tmp');
    const dest = file('res-' + nonce + '.json');
    await fs.writeFile(tmp, JSON.stringify(payload), {flag:'wx',mode:0o600});
    try { await fs.rename(tmp,dest); }
    catch (err) { await fs.unlink(tmp); throw err; }
    return {sent:true};
  }
  return {error:'MODE'};
} catch (err) {
  return {error:err.code === 'ENOENT' ? 'SETUP' : 'DIRECTORY'};
}
}
