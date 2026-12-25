// Run alongside the assets with TypeScript, React and Remotion from the target project.
import {sampleContentFocus, samplePresenter, type PresenterTrack} from '../assets/remotion/Presenter';
import {faceFrame, type FaceMesh} from '../assets/remotion/ProfileMouth';

function check(ok: boolean, label: string) {
  if (!ok) throw new Error(label);
}

const allowed = new Set([
  'ParamEyeBallX', 'ParamEyeLOpen', 'ParamEyeROpen',
  'ParamMouthOpenY', 'ParamMouthFunnel', 'ParamMouthForm',
]);
for (const fps of [24, 30, 60]) {
  const shot = {start: 0, end: 4*fps, mood: 'curious', side: 'left', look: fps, lips: [[0.75, 0.5]]};
  const track: PresenterTrack = {version: 1, fps, mode: 'events', lastCueEnd: 10*fps, shots: [
    {...shot, pose: '01-present', focus: [0.6, 0.45, 1.5]},
    {...shot, pose: '02-think', start: 6*fps, end: 8*fps},
    {...shot, pose: '03-point', start: 9*fps, end: 10*fps},
  ]};
  const read = (f: number) => [samplePresenter(track, f, fps), sampleContentFocus(track, f, fps)] as const;
  const sequence = Array.from({length: 10*fps}, (_,f) => read(f));
  let blink = false;
  for (let f = sequence.length - 1; f >= 0; f--) {
    const [actor, crop] = read(f);
    check(JSON.stringify(sequence[f]) === JSON.stringify([actor, crop]), 'seek stability');
    const focus = (f >= 4*fps && f < 6*fps) || (f >= 8*fps && f < 9*fps);
    check(focus === !actor && focus === !!crop, 'exclusive visibility');
    if (!actor) continue;
    check(actor.poseId === (f < 4*fps ? '01-present' : f < 8*fps ? '02-think' : '03-point'), 'pose');
    check(actor.opacity === 1 && actor.box.x === 0.025, 'fixed placement');
    check(Object.keys(actor.params).every(key => allowed.has(key)), 'eye and lip channels only');
    if (actor.params.ParamEyeLOpen < 0.2) blink = true;
    check(actor.params.ParamMouthOpenY === (actor.localFrame ? 0 : 0.75), 'voice and silence');
  }
  check(blink, 'blink');
  check(read(5*fps)[1]?.scale === 1.5 && read(8.5*fps)[1]?.scale === 1.25, 'explicit and default focus');
  check(read(10*fps).every(v => !v), 'end of narration');
  const legacy = {...track, shots: [{...shot, nod: 1}]};
  check(samplePresenter(legacy, 1, fps)?.poseId === '01-present', 'legacy still');
  check(!sampleContentFocus(legacy, 5*fps, fps), 'no unintended zoom after last shot');
}

const base = new Float32Array([460, 180, 680, 180, 460, 340, 680, 340]);
const mesh: FaceMesh = {getPartPositions: () => ({base, deformed: base})};
const mouth = (aperture: number) => faceFrame(mesh,
  {x: 0, y: 0, z: 2, yaw: 0, pitch: 0, aperture, round: 0, smile: 0});
check(JSON.stringify(mouth(0)) === JSON.stringify(mouth(1)), 'fixed lip anchor');
console.log('Static poses, cutaways, blink, speech and random access passed at 24/30/60 fps');
