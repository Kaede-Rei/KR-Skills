// Run in a browser with Canvas 2D. The transparent overlay needs no source images.
import {drawExpression} from '../assets/remotion/StillPortrait';

type Bounds = [left: number, top: number, right: number, bottom: number];
const regions: Record<string, {mouth: Bounds; eyes: Bounds[]}> = {
  '01-present': {mouth: [525, 245, 550, 261], eyes: [[473, 205, 518, 241], [545, 191, 588, 229]]},
  '01b-gather': {mouth: [529, 255, 554, 272], eyes: []},
  '02-think': {mouth: [528, 258, 550, 275], eyes: [[470, 226, 515, 266], [534, 198, 577, 240]]},
  '02b-glance': {mouth: [578, 244, 601, 262], eyes: []},
  '03-point': {mouth: [584, 241, 608, 259], eyes: [[520, 204, 572, 248], [588, 187, 615, 219]]},
};

export function checkExpressionMasks() {
  const canvas = document.createElement('canvas');
  canvas.width = 1086;
  canvas.height = 1448;
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  if (!ctx) throw Error('Canvas 2D required');
  for (const [poseId, {mouth, eyes}] of Object.entries(regions)) {
    // The last read is neutral after a combined blink and vowel. Check for stale ink.
    for (const [blink, open] of [[0, 1], [.5, 0], [1, 0], [1, .6], [0, 0]]) {
      drawExpression(ctx, {poseId, params: {
        ParamEyeBallX: .14, ParamEyeLOpen: 1 - blink, ParamEyeROpen: 1 - blink,
        ParamMouthOpenY: open, ParamMouthForm: .1, ParamMouthFunnel: open * .5,
      }});
      const allowed = [...(blink ? eyes : []), ...(open ? [mouth] : [])];
      const hits = allowed.map(() => 0);
      const {data} = ctx.getImageData(0, 0, canvas.width, canvas.height);
      for (let i = 3; i < data.length; i += 4) {
        if (!data[i]) continue;
        const x = (i >> 2) % canvas.width;
        const y = Math.floor((i >> 2) / canvas.width);
        const k = allowed.findIndex(([l,t,r,b]) => x >= l && y >= t && x <= r && y <= b);
        if (k < 0) throw Error(poseId + ' stray pixel at ' + x + ',' + y);
        hits[k]++;
      }
      if (hits.some(n => n < 10)) throw Error(poseId + ' missing expression');
    }
  }
}
