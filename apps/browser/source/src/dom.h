#pragma once
// The DOM bindings run inside the page's isolated QuickJS context.
// Keep the dispatch function and the C++ bridge out of the global object.
static constexpr char domCode[]=R"LITE(
((native)=>{
'use strict';
delete globalThis.__host;
const host=(k,v='')=>native(k,String(v)), win=globalThis;
let nodes=new Map(),seq=0,dirty=false,doc,active=null,scripts=[],timers=new Map(),requests=new Map();
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const valid=s=>/^[a-zA-Z_][\w:.\-]*$/.test(s);
const voids=new Set('area base br col embed hr img input link meta param source track wbr'.split(' '));
function changed(){dirty=true}
function safe(f){try{return f()}catch(e){host('error',e)}}
class Event {
 constructor(type,opts={}){Object.assign(this,{type,bubbles:false,cancelable:true,defaultPrevented:false},opts)}
 preventDefault(){if(this.cancelable)this.defaultPrevented=true}
 stopPropagation(){this.stopped=true}
}
class Target {
 constructor(){this.listeners=Object.create(null)}
 addEventListener(type,fn,opts){if(fn)(this.listeners[type]??=new Map()).set(fn,!!opts?.once)}
 removeEventListener(type,fn){this.listeners[type]?.delete(fn)}
 dispatchEvent(e){
   e.target=this;
   for(let p=this;p;p=p.parentNode||(p===doc?win:null)){
     e.currentTarget=p;
     const name='on'+e.type;
     let fn=p[name];
     if(!fn && p.getAttribute?.(name))fn=safe(()=>new Function('event',p.getAttribute(name)));
     if(fn && safe(()=>fn.call(p,e))===false)e.preventDefault();
     for(const [f,once] of [...(p.listeners[e.type]||[])]){
       if(once)p.removeEventListener(e.type,f);
       safe(()=>typeof f==='function'?f.call(p,e):f.handleEvent(e));
     }
     if(!e.bubbles||e.stopped)break;
   }
   return !e.defaultPrevented;
 }
}
function simple(el,s){
 if(!el||el.nodeType!==1)return false;
 const tag=s.match(/^[\w-]+|^\*/)?.[0]||'';
 if(tag && tag!=='*' && el.localName!==tag.toLowerCase())return false;
 s=s.slice(tag.length);
 while(s){
   const m=s.match(/^([#.])([\w-]+)|^\[([\w-]+)(?:=["']?([^"'\]]*)["']?)?\]|^:(first-child|last-child|checked)/);
   if(!m)return false;
   if(m[1]==='#'&&el.id!==m[2]||m[1]==='.'&&!el.classList.contains(m[2]))return false;
   if(m[3] && (!el.hasAttribute(m[3])||m[4]!=null&&el.getAttribute(m[3])!==m[4]))return false;
   if(m[5]==='checked'&&!el.checked||m[5]==='first-child'&&el.previousElementSibling||m[5]==='last-child'&&el.nextElementSibling)return false;
   s=s.slice(m[0].length);
 }
 return true;
}
function matches(el,s){
 return s.split(',').some(sel=>{
   let list=sel.trim().replace(/\s*>\s*/g,' > ').split(/\s+/),cur=el;
   if(!simple(cur,list.pop()))return false;
   while(list.length){
     let tok=list.pop();cur=cur.parentNode;
     if(tok==='>'){if(!simple(cur,list.pop()))return false}
     else{while(cur&&!simple(cur,tok))cur=cur.parentNode;if(!cur)return false}
   }
   return true;
 })
}
function render(n,view=false){
 if(n.nodeType===3)return escape(n.data);
 const t=n.localName;
 if(!valid(t))return '';
 if(view && ['script','noscript','template','iframe','object'].includes(t))return '';
 const input=view&&t==='input',tag=input?'span':t;
 if(input&&n.type==='hidden')return '';
 let html='<'+tag+(view?' data-lb="'+n.uid+'"':'');
 const animated=view&&overrides.get(n);
 if(animated)html+=' style="'+escape((n.getAttribute('style')||'')+';'+animated)+'"';
 for(const [a,v] of Object.entries(n.attrs)){
   if(animated&&a==='style')continue;
   if(valid(a)&&(!view||a!=='data-lb'&&!a.startsWith('on')))html+=' '+a+'="'+escape(v)+'"';
 }
 if(input)html+=' data-field="yes"';
 html+='>';
 if(voids.has(tag))return html;
 if(input){
   let val=n.value||n.getAttribute('placeholder')||' ';
   if(n.type==='password')val='•'.repeat(n.value.length);
   if(n.type==='checkbox')val=n.checked?'☑':'☐';
   if(n.type==='submit'&&!n.value)val='Submit';
   html+=escape(val)+(active===n?'|':'');
 }else if(t==='style'||t==='script')html+=n.textContent;
 else if(!view||t!=='canvas')html+=n.childNodes.map(c=>render(c,view)).join('');
 return html+'</'+tag+'>';
}
function parse(html){return JSON.parse(host('parse',html))}
function make(a){
 if(typeof a==='string')return new Node('',{},a);
 let n=element(a[0],a[1]);
 for(const child of a[2]){let c=make(child);c.parentNode=n;n.childNodes.push(c)}
 return n;
}
const hyphen=p=>String(p).replace(/[A-Z]/g,c=>'-'+c.toLowerCase());
class Node extends Target {
 constructor(name,attrs={},text=null){
   super();this.uid=++seq;this.localName=name.toLowerCase();this.tagName=name.toUpperCase();
   this.nodeType=text!==null?3:1;this.data=text;this.childNodes=[];this.parentNode=null;
   this.attrs=Object.assign(Object.create(null),attrs);if(this.nodeType===1)nodes.set(this.uid,this);
 }
 get nodeName(){return this.nodeType===3?'#text':this.tagName}
 get parentElement(){return this.parentNode?.nodeType===1?this.parentNode:null}
 get children(){return this.childNodes.filter(c=>c.nodeType===1)}
 get firstChild(){return this.childNodes[0]||null}
 get lastChild(){return this.childNodes.at(-1)||null}
 get firstElementChild(){return this.children[0]||null}
 get lastElementChild(){return this.children.at(-1)||null}
 get previousElementSibling(){let a=this.parentNode?.children||[];return a[a.indexOf(this)-1]||null}
 get nextElementSibling(){let a=this.parentNode?.children||[];return a[a.indexOf(this)+1]||null}
 get ownerDocument(){return doc}
 get textContent(){return this.nodeType===3?this.data:this.childNodes.map(c=>c.textContent).join('')}
 set textContent(s){if(this.nodeType===3)this.data=String(s);else this.replaceChildren(String(s??''));changed()}
 get innerText(){return this.textContent} set innerText(s){this.textContent=s}
 get innerHTML(){return this.childNodes.map(c=>render(c)).join('')}
 set innerHTML(html){let root=parse('<!doctype html><body>'+html);this.replaceChildren(...(root[2].find(a=>a[0]==='body')?.[2]||[]).map(make))}
 get outerHTML(){return render(this)}
 appendChild(n){return this.insertBefore(n,null)}
 insertBefore(n,b){
   if(!(n instanceof Node)||n.contains(this))throw Error('Hierarchy');
   if(b===n)return n;
   n.remove();let i=b?this.childNodes.indexOf(b):this.childNodes.length;
   if(i<0)throw Error('Missing child');
   n.parentNode=this;this.childNodes.splice(i,0,n);changed();return n
 }
 append(...items){for(let n of items)this.appendChild(n instanceof Node?n:doc.createTextNode(n))}
 prepend(...items){let b=this.firstChild;for(let n of items)this.insertBefore(n instanceof Node?n:doc.createTextNode(n),b)}
 replaceChildren(...items){for(let c of this.childNodes)c.parentNode=null;this.childNodes=[];this.append(...items);changed()}
 removeChild(n){if(n.parentNode!==this)throw Error('Missing child');n.remove();return n}
 remove(){if(this.parentNode){let a=this.parentNode.childNodes;a.splice(a.indexOf(this),1);this.parentNode=null;changed()}}
 contains(n){for(;n;n=n.parentNode)if(n===this)return true;return false}
 getAttribute(k){return this.attrs[String(k).toLowerCase()]??null}
 setAttribute(k,v){k=String(k).toLowerCase();if(valid(k)){this.attrs[k]=String(v);changed()}}
 hasAttribute(k){return this.getAttribute(k)!=null}
 removeAttribute(k){delete this.attrs[String(k).toLowerCase()];changed()}
 get classList(){
   let a=()=>this.className.split(/\s+/).filter(Boolean);
   return {contains:c=>a().includes(c),add:(...c)=>this.className=[...new Set([...a(),...c])].join(' '),
     remove:(...c)=>this.className=a().filter(k=>!c.includes(k)).join(' '),
     toggle:(c,on=!a().includes(c))=>{this.classList[on?'add':'remove'](c);return on}};
 }
 get style(){
   let get=()=>Object.fromEntries((this.getAttribute('style')||'').split(';').filter(x=>x.includes(':')).map(s=>[s.slice(0,s.indexOf(':')).trim(),s.slice(s.indexOf(':')+1).trim()]));
   let set=(p,v)=>{let o=get();o[hyphen(p)]=v;this.setAttribute('style',Object.entries(o).filter(x=>x[1]).map(x=>x.join(':')).join(';'));return true};
   return new Proxy({setProperty:set,getPropertyValue:p=>get()[p]||'',removeProperty:p=>set(p,'')},{
     get:(t,p)=>p==='cssText'?this.getAttribute('style')||'':t[p]??get()[hyphen(p)]??'',
     set:(t,p,v)=>p==='cssText'?(this.setAttribute('style',v),true):set(p,v)});
 }
 set style(v){this.setAttribute('style',v)}
 get dataset(){return new Proxy({},{get:(_,p)=>this.getAttribute('data-'+hyphen(p))??undefined,set:(_,p,v)=>(this.setAttribute('data-'+hyphen(p),v),true)})}
 matches(s){return matches(this,s)}
 closest(s){for(let n=this;n;n=n.parentElement)if(n.matches(s))return n;return null}
 querySelectorAll(s){let out=[];function visit(n){for(let c of n.children){if(matches(c,s))out.push(c);visit(c)}}visit(this);return out}
 querySelector(s){return this.querySelectorAll(s)[0]||null}
 getElementsByTagName(s){return this.querySelectorAll(s)}
 getElementsByClassName(s){return this.querySelectorAll('.'+s)}
 focus(){if(active===this)return;active?.blur();active=this;this.dispatchEvent(new Event('focus'));changed()}
 blur(){if(active===this){active=null;this.dispatchEvent(new Event('blur'));changed()}}
 click(){click(this)}
 submit(){submit(this)}
}
for(const p of ['id','className','value','type','name','href','src','title','placeholder','action','method']){
 const k=p==='className'?'class':p;
 Object.defineProperty(Node.prototype,p,{get(){return this.getAttribute(k)||''},set(v){this.setAttribute(k,v)}})
}
for(const p of ['checked','hidden','disabled','readOnly']){
 Object.defineProperty(Node.prototype,p,{get(){return this.hasAttribute(p)},set(v){if(v)this.setAttribute(p,'');else this.removeAttribute(p)}})
}
class Document extends Node{
 constructor(){super('#document');this.nodeType=9;this.readyState='loading'}
 get documentElement(){return this.firstElementChild}
 get body(){return this.querySelector('body')}
 get head(){return this.querySelector('head')}
 get title(){return this.querySelector('title')?.textContent||''}
 set title(v){let el=this.querySelector('title');if(!el){el=this.createElement('title');this.head.append(el)}el.textContent=v}
 get activeElement(){return active||this.body}
 get location(){return win.location}
 get URL(){return win.location.href}
 getElementById(id){for(let n of nodes.values())if(n.id===String(id)&&this.contains(n))return n;return null}
 createElement(t){return element(String(t))}
 createTextNode(s){return new Node('',{},String(s))}
 write(s){this.body.append(...(parse('<body>'+s)[2].find(a=>a[0]==='body')?.[2]||[]).map(make))}
}
)LITE";
static constexpr char domTail[]=R"LITE(
function submit(f){
 if(!f||!f.dispatchEvent(new Event('submit',{bubbles:true})))return;
 if(f.method.toLowerCase()==='post'){host('error','Only GET forms supported');return}
 let parts=f.querySelectorAll('input[name]').filter(n=>!n.disabled&&(n.type!=='checkbox'||n.checked)&&n.type!=='password').map(n=>encodeURIComponent(n.name)+'='+encodeURIComponent(n.value));
 host('go',(f.action||loc.href).split(/[?#]/)[0]+'?'+parts.join('&'))
}
function click(n){
 if(!n||n.disabled)return;
 let el=n.closest('a,button,input');
 if(el?.localName==='input')el.focus();else active?.blur();
 if(!n.dispatchEvent(new Event('click',{bubbles:true}))||!el)return;
 if(el.localName==='a'&&el.hasAttribute('href'))host('go',el.href);
 else if(el.type==='checkbox'){el.checked=!el.checked;el.dispatchEvent(new Event('change',{bubbles:true}))}
 else if(el.type==='submit'||el.localName==='button'&&!el.type)submit(el.closest('form'));
}
const loc={get href(){return host('url')},set href(u){host('go',u)},assign(u){host('go',u)},replace(u){host('go',u)},reload(){host('go',loc.href)},toString(){return loc.href}};
Object.defineProperty(win,'location',{get:()=>loc,set:v=>loc.href=v});
let frameTime=0;
function timer(fn,ms,repeat,args){
 if(timers.size>=96||typeof fn!=='function')return 0;
 let id=++seq,delay=Math.max(16,Number(ms)||0);timers.set(id,{fn,due:Date.now()+delay,repeat,delay,args});return id
}
function fetch(url,opts={}){
 return new Promise((resolve,reject)=>{
  if(requests.size>=12||opts.method&&opts.method!=='GET')return reject(Error('Unsupported fetch'));
  const id=++seq;
  if(!host('fetch',id+' '+url))return reject(Error('Blocked URL'));
  requests.set(id,{resolve,reject})
 })
}
Object.assign(win,{window:win,self:win,Node,Element:Node,HTMLElement:Node,Event,MouseEvent:Event,Document,fetch,
 navigator:{userAgent:'LiteBrowser/1.0',language:'bg-BG'},history:{back:()=>host('back'),forward:()=>host('forward')},
 listeners:Object.create(null),alert:s=>host('alert',s),confirm:s=>!!host('confirm',s),
 console:Object.fromEntries(['log','info','warn','error'].map(k=>[k,(...a)=>host(k==='error'?'error':'log',a.join(' '))])),
 setTimeout:(f,d,...a)=>timer(f,d,false,a),setInterval:(f,d,...a)=>timer(f,d,true,a),
 clearTimeout:id=>timers.delete(id),clearInterval:id=>timers.delete(id),
 performance:{now:()=>Number(host("now"))},requestAnimationFrame:f=>timer(()=>f(frameTime),16,false,[]),cancelAnimationFrame:id=>timers.delete(id)});
for(const k of ['addEventListener','removeEventListener','dispatchEvent'])win[k]=Target.prototype[k].bind(win);
return (op,arg)=>{
 switch(op){
 case 'init':
   doc=win.document=new Document();doc.appendChild(make(parse(arg)));
   scripts=doc.querySelectorAll('script').filter(n=>!n.type||/^(text|application)\/(java|ecma)script$/i.test(n.type));
   for(const n of doc.querySelectorAll('[id]'))if(n.id&&!(n.id in win))win[n.id]=n;
   return 'ok';
 case 'next':{let n=scripts.shift();doc.currentScript=n||null;return !n?'':n.src?'@'+n.src:'='+n.textContent}
 case 'ready':
   doc.readyState='interactive';doc.dispatchEvent(new Event('DOMContentLoaded',{bubbles:true}));
   doc.readyState='complete';win.dispatchEvent(new Event('load'));
   if(doc.body?.getAttribute('onload'))safe(()=>new Function(doc.body.getAttribute('onload')).call(doc.body));
   break;
 case 'resize':[win.innerWidth,win.innerHeight]=arg.split(' ').map(Number);win.dispatchEvent(new Event('resize'));break;
 case 'sheet':{
   const i=arg.indexOf('\n');sheets.set(arg.slice(0,i),arg.slice(i+1));changed();break;
 }
 case 'draw':{
   const events=updateMotion(arg===''?Number(host('now')):Number(arg));
   let s='';
   if(dirty||animatedLayout){
     s='<!doctype html>'+render(doc.documentElement,true);
     dirty=animatedLayout=false
   }
   for(const event of events)event();
   return s
 }
 case 'click':click(nodes.get(Number(arg)));break;
 case 'paste':
   if(active?.localName==='input'&&!active.readOnly&&!active.disabled){
     active.value=(active.value+arg).slice(0,4096);active.dispatchEvent(new Event('input',{bubbles:true}))
   }break;
 case 'key':{
   let n=active||doc.body;if(!n?.dispatchEvent(new Event('keydown',{key:arg,bubbles:true})))break;
   if(arg==='Enter'){submit(active?.closest('form'));break}
   if(!active||active.readOnly||active.localName!=='input'||['button','submit','checkbox'].includes(active.type))break;
   if(arg==='Backspace')active.value=Array.from(active.value).slice(0,-1).join('');
   else if(active.value.length<4096)active.value+=arg;
   active.dispatchEvent(new Event('input',{bubbles:true}));break;
 }
 case 'tick':{
   frameTime=Number(host("now"));let time=Date.now();for(let [id,t] of [...timers])if(timers.has(id)&&t.due<=time){
     if(t.repeat)t.due=time+t.delay;else timers.delete(id);
     safe(()=>t.fn(...t.args))
   }break;
 }
 case 'response':{
   let i=arg.indexOf(' '),j=arg.indexOf(' ',i+1),id=Number(arg.slice(0,i)),status=Number(arg.slice(i+1,j)),s=arg.slice(j+1),q=requests.get(id);
   requests.delete(id);if(q)status?q.resolve({ok:status>=200&&status<300,status,text:async()=>s,json:async()=>JSON.parse(s)}):q.reject(Error('Network error'));break;
 }
 }
 return '';
}
})(globalThis.__host)
)LITE";
