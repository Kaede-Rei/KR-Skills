// Atlas / LangCore ai-gpt, calibrated on the approved 6.6 s dialogue.
// Use the same fixed neutral face mesh for the entire shot, with the jaw disabled.
// See references/presentation/mouth.md for the reference angles and canvas transform.
export interface FaceMesh {
  getPartPositions(id: string): {base: Float32Array; deformed: Float32Array} | null;
}

const clamp = (n: number) => Math.min(1, Math.max(0, n));
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const ease = (t: number, a: number, b: number) => {
  const s = clamp((t - a) / (b - a));
  return s * s * s * (10 - 15 * s + 6 * s * s);
};

type P = [number,number];
type Landmark = (x:number,y:number)=>P;
export type FaceView = {z:number; x:number; y:number; yaw:number; pitch:number; aperture:number; round:number; smile:number};
const dist=(a:P,b:P)=>Math.hypot(a[0]-b[0],a[1]-b[1]);

// Find the triangle of the *deformed* rig that contains a rest-space landmark.
// The UV mesh can be refined nonuniformly by the renderer, particularly along the chin.
function landmark(live:FaceMesh,id:string,view:FaceView):Landmark{
  const mesh=live.getPartPositions(id);
  if(!mesh) throw Error('Missing expression anchor '+id);
  const {base,deformed:d}=mesh;
  let stride=2;
  while(stride<base.length && base[stride+1]===base[1])stride+=2;
  if (stride < 4 || base.length < stride * 2 || base.length % stride !== 0 || d.length !== base.length) {
    throw new Error('Invalid face grid for ' + id);
  }
  return (x,y)=>{
    let l=0,t=0;
    while(l+4<stride && base[l+2]<x) l+=2;
    while(t+2*stride<base.length && base[t+stride+1]<y)t+=stride;
    const i=t+l;
    const u=clamp((x-base[i])/(base[i+2]-base[i]));
    const v=clamp((y-base[i+1])/(base[i+stride+1]-base[i+1]));
    const coord=(j:number)=>u+v<=1 ? d[j]*(1-u-v)+d[j+2]*u+d[j+stride]*v :
      d[j+stride+2]*(u+v-1)+d[j+2]*(1-v)+d[j+stride]*(1-u);
    return [view.x+(coord(i)-576)*view.z,view.y+(coord(i+1)-39)*view.z];
  };
}

// Evaluate the facial midline in the current pose, independently of the phoneme.
// Eye line gives roll. Nose and chin place the lip seam; cheeks constrain its local slope.
export function faceFrame(live:FaceMesh,view:FaceView) {
  const skin=landmark(live,'face_base',view);
  // Alpha centroid is the white highlight at y=265.84. Locate the dark tip itself.
  const nose=landmark(live,'nose',view)(560.695,270.782);
  const chin=skin(576.48,307.86);
  const a=skin(530.37,259.23), b=skin(597.7,240.41);
  const left=skin(544.6,289.9), right=skin(592.8,276.42);
  const axis=(p:P,q:P)=>Math.atan2(q[1]-p[1],q[0]-p[0]);
  const eye=axis(a,b),cheek=axis(left,right);
  const twist=axis(nose,chin)-Math.PI/2;
  // The mouth in the supplied drawing is nearly level even though the eyes slope up.
  // Keep the measured lip cant relative to the rest pose, then follow changes in roll.
  const headRoll=eye*.60+cheek*.34+twist*.06;
  // A line of ten pixels barely carries direction. As the corners spread, the
  // outer part turns with the facial plane; the middle stroke keeps its slight arch.
  const angle=headRoll+.054-.034*ease(Math.abs(view.yaw),0,8);
  const cos=Math.cos(angle),sin=Math.sin(angle);
  const span=dist(a,b);
  const depth=dist(nose,chin);
  // The original drawing already faces slightly to the viewer's left.
  const yaw=-.093+Math.asin(Math.sin(.66)*view.yaw/30);
  const pitch=.28*view.pitch/30;
  // Fit to user-supplied art: left/right pupils (276.27,397.80), (377.74,367.92),
  // nose (316.75,418.56), chin (342.6,480), lip centre (331.0,444.0).
  // Solve M = N + a(C-N) + b(R-L). The local eye basis locates the lateral offset.
  // Opening changes the lip outlines, never the facial landmarks or the seam anchor.
  const seam=.431-.008*Math.sin(pitch);
  const side=span*(.0302-.019*Math.sin(yaw+.093));
  const cx=mix(nose[0],chin[0],seam)+side*Math.cos(headRoll);
  const cy=mix(nose[1],chin[1],seam)+side*Math.sin(headRoll);
  if(!Number.isFinite(cx+cy+angle)||span<75||depth<39)throw new Error('Unexpected face geometry');
  return {nose,chin,cx,cy,yaw,pitch,cos,sin,span,depth,angle};
}

// Draw in surface coordinates. Each point of every contour is projected separately:
// the receding lip is shorter, the near corner rolls around the cheek, the jaw stays fixed.
export function lips(g:CanvasRenderingContext2D,live:FaceMesh,view:FaceView,debug=false){
  const frame=faceFrame(live,view);
  g.clearRect(0,0,g.canvas.width,g.canvas.height);
  if(debug){
    const {nose,chin}=frame;
    g.save();
    g.strokeStyle='#4869b9bb';g.lineWidth=1.3;g.beginPath();g.moveTo(...nose);g.lineTo(...chin);g.stroke();
    for(const p of [nose,chin]){g.fillStyle='#4869b9';g.beginPath();g.arc(p[0],p[1],2,0,Math.PI*2);g.fill()}
    g.restore();
  }
  paintLips(g,frame,view,'mesh');
}

// The caller owns the transparent overlay. The same projection also works with
// the five fixed drawings, which have measured lip anchors and softer linework.
type Anchor = Pick<ReturnType<typeof faceFrame>, 'cx'|'cy'|'span'|'depth'|'angle'|'yaw'|'pitch'>;
export function paintLips(g:CanvasRenderingContext2D,anchor:Anchor,
  view:Pick<FaceView,'aperture'|'round'|'smile'>,source:'mesh'|'portrait') {
  const {cx,cy,span,depth,angle,yaw,pitch}=anchor;
  const cos=Math.cos(angle),sin=Math.sin(angle);
  const still=source==='portrait';
  const open=clamp(view.aperture),round=clamp(view.round),smile=view.smile;
  const onset=ease(open,.02,.185);
  const r=span*(still ? .063+.002*smile+.017*ease(open,0,.38)+.018*open-.015*round*onset
    : .0485+.004*smile+.024*ease(open,0,.38)+.022*open-.023*round);
  const h=(still ? .006+.166*open+.014*round : .008+.183*open+.016*round)*depth*ease(open,.016,.16);
  const w=span*(still ? .0105 : .0093);
  const rho=span*.25;
  const ct=Math.cos(yaw),st=Math.sin(yaw);
  const cp=Math.cos(pitch),sp=Math.sin(pitch);
  const point=(x:number,y:number,layer=0):P=>{
    const phi=x*r/rho;
    const q=layer*span*.0023;
    const arc=rho*Math.sin(phi);
    const dz=rho*(Math.cos(phi)-1)+q-y*.22;
    const u=arc*ct+dz*st, v=y*cp+(arc*st-dz*ct)*sp;
    const z=dz*ct-arc*st+y*sp;
    const lens=1/(1-z/(span*3.8));
    return [cx+(u*cos-v*sin)*lens,cy+(u*sin+v*cos)*lens];
  };
  const flat=(x:number)=>span*(-.002-.003*smile+(.008-.012*smile)*x*x
    +.0083*x*(1-ease(open,.025,.48))-.002*x*x*x);
  const edge=span*(.003-.008*smile)*onset;
  const top=(x:number)=>flat(x)+edge*x*x-h*(.30-.055*round)*Math.pow(Math.max(0,1-x*x),.62);
  const bot=(x:number)=>flat(x)+edge*x*x+h*(.70+.055*round)*Math.pow(Math.max(0,1-x*x),.37);
  const trace=(x0:number,x1:number,fn:(x:number)=>number,layer=0,begin=true)=>{
    for(let j=0;j<=32;j++){
      const x=mix(x0,x1,.5-.5*Math.cos(Math.PI*j/32));
      const p=point(x,fn(x),layer);
      if(j===0&&begin)g.moveTo(...p);else g.lineTo(...p);
    }
  };
  g.save();g.lineCap='round';g.lineJoin='round';
  if(still) g.globalAlpha*=.67+.22*onset;
  const aperture=()=>{
    g.beginPath();trace(-1,1,top);trace(1,-1,bot,0,false);g.closePath();
  };
  const outline=still ? '#5a3144db' : '#552537e9';
  if(h>.26){
    aperture();g.save();g.clip();
    const body=g.createLinearGradient(...point(0,top(0)),...point(0,bot(0)));
    body.addColorStop(0,still ? '#7b4559' : '#613746');
    body.addColorStop(.60,still ? '#b96f7c' : '#a65769');
    body.addColorStop(1,still ? '#d5828b' : '#c47a86');
    g.fillStyle=body;g.fill();
    // Dorsum of the tongue: visible through the aperture from below.
    g.beginPath();trace(-1,1,u=>h*(.072+.20*u*u+.055*round),-.55);
    trace(1,-1,()=>h*1.32,-.55,false);g.closePath();
    const tint=g.createLinearGradient(...point(0,-h*.03),...point(0,h*.55));
    tint.addColorStop(0,'#c8808d');tint.addColorStop(1,'#e79ea6');
    g.fillStyle=tint;g.fill();g.lineWidth=w*.56;g.strokeStyle='#7c3e4d99';g.stroke();
    if(open>.19){
      g.globalAlpha=(still ? .78*g.globalAlpha : 1)*ease(open,.19,.41)*(1-.80*round);
      const tooth=Math.min(h*.235,span*.0168);
      g.beginPath();trace(-1,1,()=>-h,0);
      trace(1,-1,u=>top(0)+tooth*(1-.35*u*u),0,false);g.closePath();
      g.fillStyle='#fff8fd';g.fill();g.strokeStyle='#58293c';g.lineWidth=w*.50;g.stroke();
    }
    g.restore();
    // Fine ink at the top and outer corners, softer and lighter under the tongue.
    aperture();g.strokeStyle='#a9667180';g.lineWidth=w*.85;g.stroke();
    g.beginPath();trace(-1,1,top,0);g.strokeStyle=outline;g.lineWidth=w*(.85+.14*open);g.stroke();
    for(const sign of [-1,1]){
      g.beginPath();trace(sign,sign*.89,bot);g.strokeStyle='#672f40';g.lineWidth=w*.78;g.stroke();
    }
  }else{
    // A small interruption in the closed lip, just as in clean two-stroke anime linework.
    for(const sign of [-1,1]){
      g.beginPath();
      trace(sign*.024,sign,x=>flat(x)-w*(.22+.38*Math.abs(x)),1);
      trace(sign,sign*.024,x=>flat(x)+w*(.09+.59*Math.abs(x)),1,false);g.closePath();
      const ink=g.createLinearGradient(...point(0,0),...point(sign,0));
      ink.addColorStop(0,'#ad6a7590');ink.addColorStop(.46,'#75404cce');ink.addColorStop(1,'#582d3e');
      g.fillStyle=ink;g.fill();
      g.fillStyle='#572e3d';g.beginPath();g.arc(...point(sign,flat(sign)),w*.53,0,Math.PI*2);g.fill();
    }
  }
  g.beginPath();trace(-.5,-.18,x=>bot(0)+w*1.8-w*(x+.3)**2,1);
  g.strokeStyle=still ? '#ffffff50' : '#ffffffcc';g.lineWidth=w*.85;g.stroke();
  g.restore();
}
