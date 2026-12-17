import type {ReactNode} from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';

type Shot = {
  start: number;
  end: number;
  side: string;
  mood: string;
  look?: number;
  nod?: number;
  lips: number[][];
};

export type PresenterTrack = {
  version: number;
  fps: number;
  mode: string;
  shots: Shot[];
};

const smooth = (u: number) => {
  const t = Math.max(0, Math.min(1, u));
  return t * t * (3 - 2 * t);
};

// All time is derived from the composition frame, including blinks and gaze.
export const samplePresenter = (track: PresenterTrack, frame: number, fps: number) => {
  if (track.version !== 1 || track.fps !== fps) {
    throw new Error('Check the track version and compile with the composition fps');
  }
  const shot = track.shots.find(s => frame >= s.start && frame < s.end);
  if (!shot) return null;

  const local = frame - shot.start;
  const t = local / fps;
  const left = shot.side === 'left';
  const sign = left ? 1 : -1;
  const look = shot.look === undefined ? -1 : (frame - shot.look) / fps;
  const nod = shot.nod === undefined ? -1 : (frame - shot.nod) / fps;
  const dip = nod < 0 || nod > 0.48 ? 0 : Math.sin(nod * Math.PI / 0.48) ** 2;
  const phase = (t + 1.38) % 4.07;
  const blink = smooth(phase / 0.07) * (1 - smooth((phase - 0.08) / 0.115));
  const [open, round] = shot.lips[local] ?? [0, 0];
  const fade = Math.max(1, Math.min((shot.end - shot.start) / 3, 0.16 * fps));

  return {
    localFrame: local,
    shot,
    opacity: smooth(Math.min(local + 1, shot.end - frame) / fade),
    // Fractions of the frame. Fit the artwork within the box without mirroring.
    box: {x: left ? 0.025 : 0.715, y: 0.16, width: 0.26, height: 0.63},
    params: {
      ParamEyeBallX: sign * 0.53 * smooth(look / 0.14),
      ParamAngleX: sign * 9 * smooth((look - 0.08) / 0.33),
      ParamAngleY: -4.5 * dip,
      ParamAngleZ: shot.mood === 'curious' ? sign * 3 * smooth(t / 0.42) : 0,
      ParamEyeLOpen: 1 - blink,
      ParamEyeROpen: 1 - blink,
      ParamBreath: 0.5 - 0.45 * Math.cos(2 * Math.PI * t / 4.3),
      ParamMouthOpenY: open,
      ParamMouthForm: (shot.mood === 'warm' ? 0.26 : 0) - 0.32 * round,
      ParamMouthFunnel: round,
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
    <div style={{
      position: 'absolute', pointerEvents: 'none', opacity,
      left: box.x * 100 + '%', top: box.y * 100 + '%',
      width: box.width * 100 + '%', height: box.height * 100 + '%',
    }}>
      {children(pose)}
    </div>
  );
};
