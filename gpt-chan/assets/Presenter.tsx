import type {ReactNode} from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';

type Shot = {
  start: number;
  end: number;
  side: string;
  mood: string;
  pose?: string;
  focus?: number[]; // Content x, y and zoom during the following cutaway.
  look?: number;
  lips: number[][];
};

export type PresenterTrack = {
  version: number;
  fps: number;
  mode: string;
  lastCueEnd?: number;
  shots: Shot[];
};

const smooth = (u: number) => {
  const t = Math.max(0, Math.min(1, u));
  return t * t * (3 - 2 * t);
};

const checkTrack = (track: PresenterTrack, fps: number) => {
  if (track.version !== 1 || track.fps !== fps) {
    throw new Error('Check the track version and compile with the composition fps');
  }
};

// Only the demonstration layer uses this crop. The character and captions stay outside it.
export const sampleContentFocus = (track: PresenterTrack, frame: number, fps: number) => {
  checkTrack(track, fps);
  const i = track.shots.findIndex((s, j) =>
    frame >= s.end && frame < (track.shots[j + 1]?.start ?? track.lastCueEnd ?? s.end));
  if (i < 0) return null;
  const shot = track.shots[i];
  const next = track.shots[i + 1];
  const changed = next && (next.side !== shot.side ||
    (next.pose ?? '01-present') !== (shot.pose ?? '01-present'));
  if (!changed && !shot.focus) return null;
  const end = next?.start ?? track.lastCueEnd ?? shot.end;
  const [x, y, zoom] = shot.focus ?? [shot.side === 'left' ? 0.66 : 0.34, 0.5, 1.25];
  const duration = end - shot.end;
  // For a short insert, cut directly to the detail instead of a single-frame zoom pulse.
  const ramp = Math.max(1, Math.round(fps * 0.22));
  const progress = duration < 3 * ramp ? 1 : smooth(Math.min(
    frame - shot.end + 1, end - frame,
  ) / ramp);
  // Keep the frame filled when the subject is near an edge.
  const origin = (v: number) => Math.max(0, Math.min(1, (zoom * v - 0.5) / (zoom - 1)));
  return {scale: 1 + (zoom - 1) * progress, originX: origin(x), originY: origin(y)};
};

// A single still is held for the whole shot. Only eyelids, pupils and lips vary.
export const samplePresenter = (track: PresenterTrack, frame: number, fps: number) => {
  checkTrack(track, fps);
  const shot = track.shots.find(s => frame >= s.start && frame < s.end);
  if (!shot) return null;

  const local = frame - shot.start;
  const t = local / fps;
  const left = shot.side === 'left';
  const sign = left ? 1 : -1;
  const look = shot.look === undefined ? -1 : (frame - shot.look) / fps;
  const phase = (t + 1.38) % 4.07;
  const blink = smooth(phase / 0.07) * (1 - smooth((phase - 0.08) / 0.115));
  const [open, round] = shot.lips[local] ?? [0, 0];

  return {
    localFrame: local,
    shot,
    poseId: shot.pose ?? '01-present',
    opacity: 1,
    // Fractions of the frame. Fit the artwork within the box without mirroring.
    box: {x: left ? 0.025 : 0.715, y: 0.16, width: 0.26, height: 0.63},
    params: {
      ParamEyeBallX: sign * 0.14 * smooth(look / 0.18),
      ParamEyeLOpen: 1 - blink,
      ParamEyeROpen: 1 - blink,
      ParamMouthOpenY: open,
      ParamMouthForm: open ? (shot.mood === 'warm' ? 0.12 : 0) - 0.20 * round : 0,
      ParamMouthFunnel: open ? round : 0,
    },
  };
};

export type PresenterPose = NonNullable<ReturnType<typeof samplePresenter>>;

// Put this on the root timeline. A nested Sequence needs its absolute start frame.
export const Presenter = ({track, offset = 0, children}: {
  track: PresenterTrack;
  offset?: number;
  children: (pose: PresenterPose) => ReactNode;
}) => {
  const frame = useCurrentFrame() + offset;
  const {fps} = useVideoConfig();
  const pose = samplePresenter(track, frame, fps);
  if (!pose) return null;
  const {box, opacity} = pose;
  return (
    <div key={pose.poseId} style={{
      position: 'absolute', pointerEvents: 'none', opacity,
      left: box.x * 100 + '%', top: box.y * 100 + '%',
      width: box.width * 100 + '%', height: box.height * 100 + '%',
    }}>
      {children(pose)}
    </div>
  );
};
