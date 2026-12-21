import {useLayoutEffect, useRef} from 'react';
import {Img, staticFile} from 'remotion';
import type {PresenterPose} from './Presenter';
import {paintLips} from './ProfileMouth';

type G = CanvasRenderingContext2D;
type Expression = Pick<PresenterPose, 'poseId' | 'params'>;
type Eye = [outerX:number, outerY:number, innerX:number, innerY:number,
  height:number, depth:number, direction:1|-1];
type Registration = {
  // Coordinates in the uncropped illustration. Radius covers the original closed
  // lip seam. The colour is sampled just above it, clear of the fingertip.
  lip: [cx:number,cy:number,angle:number,yaw:number,span:number,depth:number,radius:number];
  skin: string;
  eyes?: [Eye, Eye | 'profile'];
};

const drawings: Record<string, Registration> = {
  '01-present': {
    lip: [537.7,252.45,-.128,-.042,69,41,11], skin: '254,235,239',
    eyes: [[479,223.2,514.8,219.6,7.9,11.1,1],[581.5,204.2,548.3,210.8,6.7,12.2,-1]],
  },
  '01b-gather': {lip: [541.6,262.9,-.21,-.02,68,39,10.5], skin: '254,237,240'},
  '02-think': {
    lip: [538.8,265.7,-.357,-.106,68,41,9.3], skin: '254,239,240',
    eyes: [[477,249.4,509.4,239.5,6.6,10.9,1],[568.6,210.7,539.3,222.6,7.1,11.8,-1]],
  },
  '02b-glance': {lip: [589.25,252.15,-.397,.54,68,40,9.5], skin: '254,242,244'},
  '03-point': {
    lip: [595.9,249.35,-.431,.618,69,40,9.6], skin: '253,236,238',
    eyes: [[528,230.3,565.8,216.7,5.5,12.1,1],'profile'],
  },
};
const width = 1086;
const height = 1448;
const ease = (value: number, low: number, high: number) => {
  const t = Math.max(0, Math.min(1, (value - low) / (high - low)));
  return t*t*t*(10 - 15*t + 6*t*t);
};

// Each eye has fixed corners. The receding eyelid in the pointing pose has
// its own contour. Closed eyes and unregistered eyes retain the original ink.
function profileLid(g:G,t:number){
 g.save();
 const skin=g.createLinearGradient(595,191,599,217);
 skin.addColorStop(0,'#ffd8df');skin.addColorStop(.57,'#ffeded');skin.addColorStop(1,'#ffe3e3');
 const out=192.2+12*t,i=206+3*t;
 g.globalAlpha=Math.min(1,5.25*t);
 g.beginPath();g.moveTo(590.8,207.6);
 g.bezierCurveTo(591.4,196,600,188.2,610,189.8);
 g.lineTo(613.3,190.1);g.lineTo(607.8,196);g.lineTo(606.1,out+1.5);
 g.bezierCurveTo(602,192+21*t,595,201+14*t,591.6,i+1);
 g.closePath();g.fillStyle=skin;g.fill();
 if(t>.52){
  g.save();g.globalAlpha=ease(t,.52,.84);
  g.beginPath();g.moveTo(591,206);g.lineTo(604.4,198);
  g.lineTo(605.4,210.5);g.bezierCurveTo(604,217.7,595.8,219.5,593.2,213.5);
  g.closePath();g.fill();g.restore();
 }
 g.beginPath();g.moveTo(591.8,i);
 g.bezierCurveTo(595,196.5+18*t,602,190.5+20*t,606.4,out-1.4);
 g.lineTo(609.5,out-1.9);g.lineTo(606.5,out+1.3);
 g.bezierCurveTo(603,194.5+19*t,596,200+15*t,591.8,i);
 g.fillStyle='#4b263fed';g.fill();g.restore();
}
function lid(g:G,eye:Eye,b:number){
 const [x,y,u,v,h,d,sign]=eye;
 g.save();g.translate(x,y);g.rotate(Math.atan2(sign*(v-y),sign*(u-x)));g.scale(sign,1);
 const len=Math.hypot(u-x,v-y);
 const ink=g.createLinearGradient(0,-h-1,0,d+3);
 ink.addColorStop(0,'#ffd9e0');ink.addColorStop(.58,'#ffeded');ink.addColorStop(1,'#ffe6e4');
 const s=(1-b)*(-h)+b*d*.85,k=b*4;
 g.globalAlpha=Math.min(1,b*4.8);
 g.beginPath();g.moveTo(-2.3,.18);g.bezierCurveTo(1,-h*1.46,len*.78,-h*1.66,len+1.2,0);
 g.lineTo(len+1,k);g.bezierCurveTo(len*.78,k+s*1.3,len*.23,k+s*1.3,0,k+2);g.closePath();
 g.fillStyle=ink;g.fill();
 if(b>.56){
   g.save();
   g.globalAlpha=ease(b,.56,.9);
   g.beginPath();g.moveTo(-.8,1);
   g.bezierCurveTo(3,d*1.68,len*1.07,d*1.8,len+.25,2.2);
   g.lineTo(len,1);g.closePath();g.fill();
   g.restore();
 }
 g.beginPath();g.moveTo(-3,k-1);g.lineTo(2,k-2.1);
 g.bezierCurveTo(len*.31,k+s-3.45,len*.77,k+s*1.09-2.9,len+1,k);
 g.bezierCurveTo(len*.73,k+s*1.12+1,len*.36,k+s+1.72,2,k+1.6);g.closePath();g.fillStyle='#4e2943ed';g.fill();
 for(let j=0;j<3;j++){
   const a=2+j*2.6,yy=k+j*s*.15;
   g.beginPath();g.moveTo(a,yy-.7);
   g.lineTo(a-3,yy+2.6*b);g.lineTo(a+2,yy+1);g.fill();
 }
 g.restore();
}

export function drawExpression(g: G, {poseId, params}: Expression) {
  g.clearRect(0, 0, width, height);
  if (!Object.hasOwn(drawings, poseId)) throw Error('Uncalibrated drawing: ' + poseId);
  const {lip, skin, eyes} = drawings[poseId];
  if (eyes) {
    const left = 1 - params.ParamEyeLOpen;
    const right = 1 - params.ParamEyeROpen;
    if (left > .005) lid(g, eyes[0], left);
    if (right > .005) {
      if (eyes[1] === 'profile') profileLid(g, right);
      else lid(g, eyes[1], right);
    }
  }
  // Silence shows the untouched original drawing, including the closed mouth.
  if (params.ParamMouthOpenY < .04) return;
  const [cx,cy,angle,yaw,span,depth,radius] = lip;
  g.save();
  g.translate(cx, cy);
  g.rotate(angle);
  g.scale(radius, depth * .09);
  const cover = g.createRadialGradient(0, 0, 0, 0, 0, 1);
  cover.addColorStop(0, 'rgba(' + skin + ',1)');
  cover.addColorStop(.77, 'rgba(' + skin + ',1)');
  cover.addColorStop(1, 'rgba(' + skin + ',0)');
  g.fillStyle = cover;
  g.fillRect(-1, -1, 2, 2);
  g.restore();
  paintLips(g, {cx,cy,angle,yaw,span,depth,pitch:.01}, {
    aperture: Math.min(.82, params.ParamMouthOpenY * .9),
    round: params.ParamMouthFunnel,
    smile: params.ParamMouthForm,
  }, 'portrait');
}

const fit = {position:'absolute', inset:0, width:'100%', height:'100%', objectFit:'contain'} as const;
const checkSize = (image: HTMLImageElement) => {
  if (image.naturalWidth !== width || image.naturalHeight !== height) {
    throw Error('Expected a full 1086 × 1448 portrait with the original registration');
  }
};

// Use inside Presenter. No frame counter or body transforms reach the portrait.
export function StillPortrait({poseId, params}: Expression) {
  const overlay = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const ctx = overlay.current?.getContext('2d');
    if (!ctx) throw Error('Canvas 2D is required for portrait expressions');
    drawExpression(ctx, {poseId, params});
  }, [poseId, params]);
  return <>
    <Img src={staticFile('body-poses/' + poseId + '.png')} style={fit} onImageFrame={checkSize} />
    <canvas ref={overlay} style={fit} width={width} height={height} />
  </>;
}
