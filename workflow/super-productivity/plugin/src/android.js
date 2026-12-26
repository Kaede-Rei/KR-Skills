// Host only. The Android app bundles Capacitor Filesystem. Its availability
// is a runtime capability, not a guarantee of the SP plugin API.
function androidTarget(cap){
  try{
    if(cap?.getPlatform?.()!=='android')return {android:false};
    let fs=cap.Plugins?.Filesystem;
    if(!fs&&cap.isPluginAvailable?.('Filesystem'))fs=cap.registerPlugin?.('Filesystem');
    if(['stat','readFile','writeFile'].every(k=>typeof fs?.[k]==='function'))return {android:true,fs};
  }catch{}
  return {android:true};
}
const phonePath='SP-History/SP-Calendar.ics';
async function writePhoneCalendar(fs,rows,prefs){
  if(!fs)throw Error('当前 SP 无法使用 Android 文件接口');
  const target={directory:'DOCUMENTS',path:phonePath};
  const read=async()=>{
    const value=await fs.readFile({...target,encoding:'utf8'});
    if(typeof value?.data!=='string')throw Error('手机日历内容无法读取');
    return value.data;
  };
  let stat;
  try{
    stat=await fs.stat({...target});
    if(!stat||stat.type!=='file')throw Error('日历文件位置已被占用');
  }catch(e){
    // Only a missing file permits creation. A denied/failed read never does.
    if(!['OS-PLUG-FILE-0008','OS-PLUG-FILE-0011','ENOENT'].includes(e?.code))throw e;
  }
  const original=stat&&stat.size!==0?await read():'';
  const next=render(rows,prefs,original);
  if(next!==original){
    // Keep the same SAF document subscribed by ICSx5. No delete/recreate.
    const write=data=>fs.writeFile({...target,data,encoding:'utf8',recursive:true});
    try{
      await write(next);
      if(await read()!==next)throw Error('手机日历回读不一致');
    }catch(e){
      // If the write truncated our own feed, restore its last complete copy.
      if(original){
        try{
          const actual=await read();
          if(actual!==original&&next.startsWith(actual))await write(original);
        }catch{}
      }
      throw e;
    }
  }
  return {ok:true,when:Date.now(),name:phonePath,count:(next.match(/BEGIN:VEVENT\r\n/g)||[]).length};
}
