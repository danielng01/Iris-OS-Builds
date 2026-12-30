#pragma once
static constexpr char motionCode[]=R"LITE(
// A page-local timeline. Keep animation overrides out of element.style.
const sheets=new Map(),painted=new Map(),overrides=new Map();
let motion=new Map(),animatedLayout=false;
const lists=s=>s.split(/,(?![^()]*\))/).map(x=>x.trim());
const words=s=>s.match(/[\w-]+\([^)]*\)|[^\s]+/g)||[];
const defaults={name:'none',duration:'0s',delay:'0s','timing-function':'ease',
 'iteration-count':'1',direction:'normal','fill-mode':'none','play-state':'running'};
function shorthand(value){
 const a={...defaults};let times=0;
 for(let v of words(value)){
   if(/^-?[\d.]+m?s$/.test(v))a[times++?'delay':'duration']=v;
   else if(/^(linear|ease|ease-in|ease-out|ease-in-out|step-start|step-end)$|^(steps|cubic-bezier)\(/.test(v))a['timing-function']=v;
   else if(v==='infinite'||Number.isFinite(+v))a['iteration-count']=v;
   else if(/^(normal|reverse|alternate|alternate-reverse)$/.test(v))a.direction=v;
   else if(/^(forwards|backwards|both|none)$/.test(v))a['fill-mode']=v;
   else if(/^(paused|running)$/.test(v))a['play-state']=v;
   else a.name=v
 }
 return a
}
function declarations(s){
 const out=Object.create(null);
 for(let pair of s.split(';')){
   let i=pair.indexOf(':');if(i<=0)continue;
   let k=pair.slice(0,i).trim().toLowerCase().replace(/^-webkit-/,''),v=pair.slice(i+1).replace(/!important\s*$/i,'').trim();
   if(!v||!/^[-a-z]+$/.test(k))continue;
   if(k==='animation'){
     const parts=lists(v).map(shorthand);
     for(const p of Object.keys(defaults))out['animation-'+p]=parts.map(a=>a[p]).join(',')
   }else out[k]=v
 }
 return out
}
function parseSheet(text,frames,rules){
 // Only simple qualified rules and keyframes are consumed here. litehtml
 // still receives the unmodified stylesheet for ordinary cascade and layout.
 text=text.replace(/\/\*[\s\S]*?\*\//g,'');
 const blocks=/([^{}]+)\{((?:[^{}]|\{[^{}]*\})*)\}/g;
 for(const [,head,body] of text.matchAll(blocks)){
   let name=head.trim().match(/^@(?:-webkit-)?keyframes\s+([\w-]+)$/i);
   if(name){
     const tracks=new Map();
     for(const [,labels,properties] of body.matchAll(/([^{}]+)\{([^{}]*)\}/g)){
       let props=declarations(properties);
       for(const label of lists(labels)){
         let t=label==='from'?0:label==='to'?1:label.endsWith('%')?parseFloat(label)/100:NaN;
         if(!(t>=0&&t<=1))continue;
         for(const [k,v] of Object.entries(props)){
           if(!/^(opacity|transform|background(-color)?|color|border(-[a-z]+)?-color|border-radius|width|height|left|top|right|bottom|margin(-[a-z]+)?|padding(-[a-z]+)?|font-size|letter-spacing)$/.test(k))continue;
           if(!tracks.has(k))tracks.set(k,new Map());
           tracks.get(k).set(t,[v,props['animation-timing-function']])
         }
       }
     }
     frames.set(name[1],tracks)
   }else if(!head.trim().startsWith('@')&&!body.includes('{')){
     let props=declarations(body);
     for(let sel of lists(head)){
       const score=(sel.match(/#/g)||[]).length*10000+(sel.match(/[.\[:]/g)||[]).length*100+
         (sel.match(/(^|[ >])\w/g)||[]).length;
       rules.push({sel,props,score})
     }
   }
 }
}
const ms=v=>(parseFloat(v)||0)*(v.endsWith('ms')?1:1000);
function rebuildMotion(now){
 const frames=new Map(),rules=[],next=new Map();
 const hasMotion=s=>/(?:animation|opacity|transform)\s*[-:]/i.test(s);
 const inlineNodes=doc.querySelectorAll('[style]').filter(n=>hasMotion(n.getAttribute('style')));
 const embedded=doc.querySelectorAll('style');
 if(!inlineNodes.length&&!embedded.some(n=>hasMotion(n.textContent))&&
    ![...sheets.values()].some(hasMotion)){motion=next;return}
 for(const text of sheets.values())parseSheet(text,frames,rules);
 for(const n of embedded)parseSheet(n.textContent,frames,rules);
 const relevant=o=>Object.keys(o).some(k=>k==='opacity'||k==='transform'||k.startsWith('animation-'));
 const activeRules=rules.filter(r=>relevant(r.props));
 rules.sort((a,b)=>a.score-b.score);
 for(const n of activeRules.length?doc.querySelectorAll('*'):inlineNodes){
   const inline=declarations(n.getAttribute('style')||'');
   if(!relevant(inline)&&!activeRules.some(r=>matches(n,r.sel)))continue;
   const base=Object.create(null);
   for(const r of rules)if(matches(n,r.sel))Object.assign(base,r.props);
   Object.assign(base,inline);
   let animations=[];
   for(const [index,name] of lists(base['animation-name']||'none').entries()){
     let definition=frames.get(name);
     if(!definition||name==='none')continue;
     let a={};
     for(const [k,v] of Object.entries(defaults)){
       const choices=lists(base['animation-'+k]||v);a[k]=choices[index%choices.length]
     }
     let old=motion.get(n)?.animations.find(a=>a.name===name&&a.index===index);
     let state=old?.state||{elapsed:0,last:now,started:false,ended:false,iteration:0};
     const tracks=[];
     for(let [key,values] of definition){
       const initial=base[key]??(key==='opacity'?'1':key==='transform'?'none':
         key==='background-color'?base.background||'transparent':key.includes('color')||key==='background'?'transparent':'0px');
       let stops=[...values].sort((a,b)=>a[0]-b[0]);
       if(stops[0][0]>0)stops.unshift([0,[initial]]);
       if(stops.at(-1)[0]<1)stops.push([1,[initial]]);
       tracks.push({key,stops})
     }
     if(old&&!old.paused)state.elapsed+=Math.max(0,now-state.last);
     state.last=now;
     animations.push({index,name,state,tracks,paused:a['play-state']==='paused',duration:Math.max(0,ms(a.duration)),
       delay:ms(a.delay),count:a['iteration-count']==='infinite'?Infinity:Math.max(0,+a['iteration-count']||0),
       direction:a.direction,fill:a['fill-mode'],ease:a['timing-function']})
   }
   next.set(n,{base,animations})
 }
 motion=next
}
const curves={'ease':[.25,.1,.25,1],'ease-in':[.42,0,1,1],'ease-out':[0,0,.58,1],'ease-in-out':[.42,0,.58,1]};
function easing(fn,t){
 if(fn==='linear')return t;
 if(fn.startsWith('step')){
   let n=Math.max(1,parseInt(fn.split('(')[1])||1);
   return Math.min(1,(Math.floor(t*n)+(/start/.test(fn)?1:0))/n)
 }
 if(t===0||t===1)return t;
 let curve=curves[fn]||fn.match(/-?\d*\.?\d+/g)?.map(Number);
 if(curve?.length!==4)return t;
 const [x,y,u,v]=curve,bez=(a,b,k)=>3*(1-k)*k*((1-k)*a+k*b)+k*k*k;
 let lo=0,hi=1;
 for(let i=0;i<16;i++){let mid=(lo+hi)/2;if(bez(x,u,mid)<t)lo=mid;else hi=mid}
 return bez(y,v,(lo+hi)/2)
}
const numbers=/-?(?:\d*\.)?\d+(?:e[+-]?\d+)?/gi;
const mix=(x,y,t)=>x+(y-x)*t;
function interpolate(key,a,b,t){
 if(t===0||a===b)return a;
 if(t===1)return b;
 if(key.includes('color')||key==='background'){
   const x=colorValue(a),y=colorValue(b);
   if(x!==null&&y!==null){
     const ch=n=>Math.round(mix(x>>>n&255,y>>>n&255,t));
     return 'rgba('+[ch(16),ch(8),ch(0),ch(24)/255].join(',')+')'
   }
 }
 if(key==='transform'){
   const neutral=s=>s.replace(/([a-z]+)\(([^)]*)\)/gi,(_,fn,args)=>fn+'('+args.replace(numbers,/^scale/i.test(fn)?'1':'0')+')');
   if(a==='none')a=neutral(b);if(b==='none')b=neutral(a)
 }
 let x=a.match(numbers)?.map(Number),y=b.match(numbers)?.map(Number);
 if(!x||!y||x.length!==y.length)return t<.5?a:b;
 let i=0;
 return (b==='0'?a:b).replace(numbers,()=>String(+mix(x[i],y[i++],t).toFixed(5)))
}
function sample(n,a,now,result,events){
 const s=a.state;
 if(!a.paused)s.elapsed+=Math.max(0,now-s.last);
 s.last=now;
 const time=s.elapsed-a.delay,total=a.duration?a.duration*a.count:0;
 const before=time<0,done=time>=total;
 let progress=before?0:done?Number.isFinite(a.count)?a.count:1:time/a.duration;
 const iteration=done?Math.max(0,Math.ceil(progress)-1):Math.floor(progress);
 const event=(type,elapsed)=>events.push(()=>n.dispatchEvent(new Event('animation'+type,
   {bubbles:true,animationName:a.name,elapsedTime:elapsed/1000})));
 if(!before&&!s.started){s.started=true;event('start',Math.min(total,Math.max(0,-a.delay)))}
 if(!before&&!done&&s.iteration!==iteration)event('iteration',iteration*a.duration);
 s.iteration=iteration;
 if(done&&!s.ended){s.ended=true;event('end',total)}
 if(before&&!['backwards','both'].includes(a.fill)||done&&!['forwards','both'].includes(a.fill))return;
 let t=progress-iteration;
 if(a.direction.endsWith('reverse')!==!!(a.direction.startsWith('alternate')&&iteration%2))t=1-t;
 for(const {key,stops} of a.tracks){
   let i=1;while(i<stops.length-1&&stops[i][0]<t)i++;
   const [start,[x,ease]]=stops[i-1],[end,[y]]=stops[i];
   result[key]=interpolate(key,x,y,easing(ease||a.ease,(t-start)/(end-start)))
 }
}
function matrixFor(value,w,h){
 let m=identity();
 const len=(v,size)=>v?.endsWith('%')?parseFloat(v)*size/100:parseFloat(v)||0;
 for(let [,name,args] of value.matchAll(/([a-z0-9]+)\(([^()]*)\)/gi)){
   const a=args.trim().split(/[,\s]+/),p=parseFloat(a[0]),q=parseFloat(a[1]??a[0]);
   let k=identity(),r=p*(a[0].endsWith('turn')?2*Math.PI:a[0].endsWith('rad')?1:Math.PI/180);
   switch(name.toLowerCase()){
    case 'matrix':if(a.length===6)k=a.map(Number);break;
    case 'translate':case 'translate3d':k[4]=len(a[0],w);k[5]=len(a[1],h);break;
    case 'translatex':k[4]=len(a[0],w);break;
    case 'translatey':k[5]=len(a[0],h);break;
    case 'scale':k[0]=p;k[3]=q;break;
    case 'scalex':k[0]=p;break;
    case 'scaley':k[3]=p;break;
    case 'rotate':case 'rotatez':k=[Math.cos(r),Math.sin(r),-Math.sin(r),Math.cos(r),0,0];break;
    case 'skewx':k[2]=Math.tan(r);break;
    case 'skewy':k[1]=Math.tan(r);break;
   }
   if(finite(k))m=multiply(m,k)
 }
 return m
}
function effect(n,style){
 const transform=style.transform||'none',alpha=Math.min(1,Math.max(0,Number(style.opacity??1)));
 const origin=(style['transform-origin']||'50% 50%').split(/\s+/);
 const axis=v=>v==='left'||v==='top'?[0,0]:v==='right'||v==='bottom'?[1,0]:
   !v||v==='center'?[.5,0]:v.endsWith('%')?[parseFloat(v)/100,0]:[0,parseFloat(v)];
 const m=matrixFor(transform,0,0),x=matrixFor(transform,1,0),y=matrixFor(transform,0,1);
 let params=[alpha,...m,x[4]-m[4],x[5]-m[5],y[4]-m[4],y[5]-m[5],...axis(origin[0]),...axis(origin[1])];
 if(!finite(params))return;
 const value=params.join(' ');
 if(painted.get(n)!==value){painted.set(n,value);host('effect',n.uid+' '+value)}
}
function updateMotion(now){
 if(dirty)rebuildMotion(now);
 for(let n of painted.keys())if(!motion.has(n)){delete n._computed;painted.delete(n);host('effect',n.uid)}
 for(let n of overrides.keys())if(!motion.has(n)){overrides.delete(n);animatedLayout=true}
 const events=[];
 for(const [n,{base,animations}] of motion){
   let props=Object.create(null);
   for(let a of animations)sample(n,a,now,props,events);
   n._computed={...base,...props};
   if(base.transform||base.opacity||props.transform||props.opacity||painted.has(n))
     effect(n,n._computed);
   delete props.transform;delete props.opacity;
   let css=Object.entries(props).map(([k,v])=>k+':'+v).join(';');
   if(css!==(overrides.get(n)||'')){animatedLayout=true;overrides.set(n,css)}
 }
 return events
}
win.getComputedStyle=n=>new Proxy({getPropertyValue:k=>n._computed?.[k]??n.style.getPropertyValue(k)},
 {get:(o,k)=>o[k]??o.getPropertyValue(hyphen(k))});
)LITE";
