#pragma once
static constexpr char canvasCode[]=R"LITE(
const identity=()=>[1,0,0,1,0,0];
function multiply([a,b,c,d,e,f],[u,v,w,x,y,z]){
 return [a*u+c*v,b*u+d*v,a*w+c*x,b*w+d*x,a*y+c*z+e,b*y+d*z+f]
}
const point=(m,x,y)=>[m[0]*x+m[2]*y+m[4],m[1]*x+m[3]*y+m[5]];
const finite=a=>a.every(Number.isFinite);
function colorValue(s){
 if(typeof s!=='string'||s.length>128)return null;
 const value=host('color',s);
 return value===''?null:Number(value)
}
class CanvasGradient {
 constructor(coords){this.coords=coords;this.stops=[]}
 addColorStop(offset,color){
   const c=colorValue(color);offset=Number(offset);
   if(!(offset>=0&&offset<=1)||c===null)throw RangeError('Invalid gradient stop');
   if(this.stops.length>=64)throw RangeError('Gradient limit');
   this.stops.push([offset,c]);this.stops.sort((a,b)=>a[0]-b[0])
 }
}
function paintStyle(s){
 if(!(s instanceof CanvasGradient))return [0,colorValue(s)??4278190080];
 if(s.stops.length<2)return [0,s.stops[0]?.[1]??0];
 return [s.stops.length,...s.coords,...s.stops.flat()]
}
class ImageData {
 constructor(w,h){
   if(w instanceof Uint8ClampedArray){this.data=w;this.width=h;this.height=w.length/(4*h);return}
   w=Math.trunc(w);h=Math.trunc(h);
   if(!(w>0&&h>0&&w*h<=200000))throw RangeError('ImageData size');
   this.width=w;this.height=h;this.data=new Uint8ClampedArray(w*h*4)
 }
}
class CanvasRenderingContext2D {
 constructor(canvas){this.canvas=canvas;this._reset()}
 _reset(){
   this._stack=[];this.beginPath();
   this._s={fillStyle:'#000000',strokeStyle:'#000000',globalAlpha:1,lineWidth:1,
     lineJoin:'miter',lineCap:'butt',font:'10px sans-serif',textAlign:'start',
     textBaseline:'alphabetic',matrix:identity(),clips:[],dash:[],lineDashOffset:0,imageSmoothingEnabled:true}
 }
 _call(op,args=[],extra=''){
   const c=this.canvas;
   const regions=this._s.clips;
   if(regions.length&&!['read','write','reset'].includes(op)){
     extra=regions.join('\n')+'\n'+extra;
     op='clipped '+regions.length+' '+op
   }
   return host('canvas',[c.uid,c.width,c.height,op,...args].join(' ')+'\n'+extra)
 }
 save(){if(this._stack.length<128)this._stack.push({...this._s})}
 restore(){if(this._stack.length)this._s=this._stack.pop()}
 reset(){this._reset();this._call('reset')}
 setLineDash(a){a=Array.from(a,Number);if(a.length<=32&&finite(a)&&a.every(x=>x>=0))this._s.dash=a.length%2?a.concat(a):a}
 getLineDash(){return this._s.dash.slice()}
 resetTransform(){this._s.matrix=identity()}
 setTransform(...m){
   if(m.length<2){const {a=1,b=0,c=0,d=1,e=0,f=0}=m[0]||{};m=[a,b,c,d,e,f]}
   if(m.length===6&&finite(m.map(Number)))this._s.matrix=m.map(Number)
 }
 getTransform(){const [a,b,c,d,e,f]=this._s.matrix;return {a,b,c,d,e,f}}
 transform(...m){if(m.length===6)this.setTransform(...multiply(this._s.matrix,m.map(Number)))}
 translate(x,y){this.transform(1,0,0,1,x,y)}
 scale(x,y){this.transform(x,0,0,y,0,0)}
 rotate(t){const c=Math.cos(t),s=Math.sin(t);this.transform(c,s,-s,c,0,0)}
 createLinearGradient(x,y,u,v){return new CanvasGradient([...point(this._s.matrix,x,y),...point(this._s.matrix,u,v)])}
 beginPath(){this._path=[];this._current=this._start=null}
 _add(op,...p){
   if(!finite(p))return;
   if(this._path.length>65536)throw RangeError('Path limit');
   this._path.push(op,...p);this._current=p.slice(-2);
   if(op==='M')this._start=this._current
 }
 closePath(){if(this._start){this._add('Z');this._current=this._start}}
 moveTo(x,y){this._add('M',...point(this._s.matrix,x,y))}
 lineTo(x,y){this._add(this._current?'L':'M',...point(this._s.matrix,x,y))}
 bezierCurveTo(x,y,u,v,a,b){
   if(!this._current)this.moveTo(x,y);
   const p=(x,y)=>point(this._s.matrix,x,y);
   this._add('C',...p(x,y),...p(u,v),...p(a,b))
 }
 quadraticCurveTo(x,y,a,b){
   if(!this._current)this.moveTo(x,y);
   if(!this._current)return;
   const q=point(this._s.matrix,x,y),p=point(this._s.matrix,a,b);
   const ctrl=t=>t.map((v,i)=>(v+2*q[i])/3);
   this._add('C',...ctrl(this._current),...ctrl(p),...p)
 }
 rect(x,y,w,h){this.moveTo(x,y);this.lineTo(x+w,y);this.lineTo(x+w,y+h);this.lineTo(x,y+h);this.closePath()}
 roundRect(x,y,w,h,radii=0){
   const r=Array.isArray(radii)?radii.map(Number):[Number(radii)];
   if(!r.length||r.length>4||!finite(r)||r.some(v=>v<0))throw RangeError('Invalid radius');
   let [a,b=a,c=a,d=b]=r;
   if(w<0){x+=w;w=-w;[a,b,c,d]=[b,a,d,c]}
   if(h<0){y+=h;h=-h;[a,b,c,d]=[d,c,b,a]}
   let s=Math.min(1,w/(a+b||1),w/(c+d||1),h/(a+d||1),h/(b+c||1));
   a*=s;b*=s;c*=s;d*=s;
   const q=Math.PI/2;
   this.moveTo(x+a,y);this.arc(x+w-b,y+b,b,-q,0);this.arc(x+w-c,y+h-c,c,0,q);
   this.arc(x+d,y+h-d,d,q,2*q);this.arc(x+a,y+a,a,2*q,3*q);this.closePath()
 }
 clip(rule){
   if(this._s.clips.length>=16)throw RangeError('Clip limit');
   this._s.clips=this._s.clips.concat((rule==='evenodd'?'1 ':'0 ')+this._path.join(' '))
 }
 arc(x,y,r,a,b,ccw=false){this.ellipse(x,y,r,r,0,a,b,ccw)}
 ellipse(x,y,rx,ry,angle,a,b,ccw=false){
   if(rx<0||ry<0)throw RangeError('Negative radius');
   if(!finite([x,y,rx,ry,angle,a,b]))return;
   const tau=2*Math.PI,sign=ccw?-1:1,span=sign*(b-a);
   const sweep=sign*(span>=tau?tau:span<0?(span%tau+tau)%tau:span);
   const count=Math.ceil(Math.abs(sweep)*4/tau),step=sweep/count;
   const cos=Math.cos(angle),sin=Math.sin(angle);
   const pos=(t,k=0)=>{
     let u=rx*(Math.cos(t)-k*Math.sin(t)),v=ry*(Math.sin(t)+k*Math.cos(t));
     return [x+cos*u-sin*v,y+sin*u+cos*v]
   };
   this.lineTo(...pos(a));
   for(let i=0;i<count;i++){
     const k=4/3*Math.tan(step/4);
     this.bezierCurveTo(...pos(a,k),...pos(a+step,-k),...pos(a+step));a+=step
   }
 }
 _paint(stroke){
   let s=this._s,m=s.matrix,scale=Math.sqrt(Math.abs(m[0]*m[3]-m[1]*m[2]));
   return [s.globalAlpha,...paintStyle(stroke?s.strokeStyle:s.fillStyle),
     stroke?s.lineWidth*scale:0,s.lineCap,s.lineJoin,s.lineDashOffset,s.dash.length,...s.dash]
 }
 fill(rule){if(this._path.length)this._call('path',[...this._paint(false),+(rule==='evenodd')],this._path.join(' '))}
 stroke(){if(this._path.length)this._call('path',[...this._paint(true),0],this._path.join(' '))}
 _rect(op,x,y,w,h){
   if(!finite([x,y,w,h]))return;
   const m=this._s.matrix,p=(x,y)=>point(m,x,y);
   this._call(op,[...this._paint(op==='stroke'),...p(x,y),...p(x+w,y),...p(x+w,y+h),...p(x,y+h)])
 }
 fillRect(...p){this._rect('fill',...p)}
 strokeRect(...p){this._rect('stroke',...p)}
 clearRect(...p){this._rect('clear',...p)}
 _text(op,text,x,y,max=1000000){
   const m=/([\d.]+)px\s+(.+)/i.exec(this.font);
   return this._call(op,[...this._paint(op==='outline'),...this._s.matrix,x,y,max,
      Number(m?.[1])||10,+/bold|[6-9]00/i.test(this.font),+/italic/i.test(this.font),
      this.textAlign,this.textBaseline],(m?.[2]||'sans-serif').replace(/[\r\n"']/g,'').split(',')[0]+'\n'+text)
 }
 fillText(...a){this._text('text',...a)}
 strokeText(...a){this._text('outline',...a)}
 measureText(t){return {width:Number(this._text('measure',t,0,0))}}
 drawImage(img,...a){
   if(![2,4,8].includes(a.length)||!finite(a))return;
   const canvas=img instanceof HTMLCanvasElement;
   this._call('image',[...this._s.matrix,this.globalAlpha,+this.imageSmoothingEnabled,
       canvas?img.uid:0,a.length,...a],canvas?'':img.src)
 }
 createImageData(w,h){return w instanceof ImageData?new ImageData(w.width,w.height):new ImageData(w,h)}
 getImageData(x,y,w,h){
   const out=new ImageData(w,h),s=this._call('read',[Math.trunc(x),Math.trunc(y),out.width,out.height]);
   for(let i=0;i<out.data.length;i++)out.data[i]=parseInt(s.slice(i*2,i*2+2),16);
   return out
 }
 putImageData(img,x,y){
   if(!(img instanceof ImageData)||img.data.length>800000)throw TypeError('ImageData required');
   let hex='';for(let b of img.data)hex+=b.toString(16).padStart(2,'0');
   this._call('write',[Math.trunc(x),Math.trunc(y),img.width,img.height],hex)
 }
}
for(const key of ['fillStyle','strokeStyle','globalAlpha','lineWidth','lineJoin','lineCap','font','textAlign','textBaseline','lineDashOffset','imageSmoothingEnabled']){
 Object.defineProperty(CanvasRenderingContext2D.prototype,key,{
   get(){return this._s[key]},set(v){
     if(key.endsWith('Style')&&!(v instanceof CanvasGradient)&&colorValue(v)===null)return;
     if(['globalAlpha','lineWidth','lineDashOffset'].includes(key)){
       v=Number(v);if(!Number.isFinite(v)||key==='globalAlpha'&&(v<0||v>1)||key==='lineWidth'&&v<=0)return
     }
     if(key==='imageSmoothingEnabled')v=!!v;
     else if(typeof v==='string'&&(!v||v.length>256||key!=='font'&&!key.endsWith('Style')&&/\s/.test(v)))return;
     this._s[key]=v
   }
 })
}
class HTMLCanvasElement extends Node {
 getContext(type){return type==='2d'?(this._ctx??=new CanvasRenderingContext2D(this)):null}
 _size(k,d){
   const s=this.getAttribute(k);
   return s!==null&&/^\s*\d+\s*$/.test(s)&&Number(s)<=2147483647?Number(s):d
 }
 get width(){return this._size('width',300)}
 get height(){return this._size('height',150)}
 set width(v){this.setAttribute('width',Math.trunc(v))}
 set height(v){this.setAttribute('height',Math.trunc(v))}
 setAttribute(k,v){super.setAttribute(k,v);if(/^(width|height)$/i.test(k))this._ctx?.reset()}
 removeAttribute(k){super.removeAttribute(k);if(/^(width|height)$/i.test(k))this._ctx?.reset()}
}
function element(name,attrs){
 return String(name).toLowerCase()==='canvas'?new HTMLCanvasElement('canvas',attrs):new Node(name,attrs)
}
Object.assign(win,{CanvasRenderingContext2D,HTMLCanvasElement,CanvasGradient,ImageData,devicePixelRatio:1});
)LITE";
