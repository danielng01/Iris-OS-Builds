#include "home.h"
#include "web_page.h"
#include "script.h"
#include "web_history.h"
#include <iostream>
#include <cassert>
#include <thread>
#include <fstream>
using namespace std;
// Deterministic font metrics in place of a desktop device context.
web_page::DC web_page::create_font(const lh::font_description& d,const lh::document*,lh::font_metrics* f){
 f->height=f->font_size=d.size;f->ascent=d.size*.8f;f->descent=d.size*.2f;f->x_height=8;return 1;
}
void web_page::delete_font(DC){}
float web_page::text_width(const char* s,DC){return string(s).size()*7.f;}
void web_page::draw_text(DC,const char*,DC,Color,const Box&){}
void web_page::draw_list_marker(DC,const lh::list_marker&){}
void web_page::get_image_size(const char*,const char*,lh::size&){}
static vector<pair<string,PaintTransform>> paintedImages;
void web_page::draw_image(DC,const Layer&,const Str& url,const Str&){
 paintedImages.emplace_back(url,effects.current);
}
void web_page::draw_solid_fill(DC,const Layer&,const Color&){}
void web_page::draw_linear_gradient(DC,const Layer&,const Layer::linear_gradient&){}
void web_page::draw_radial_gradient(DC,const Layer&,const Layer::radial_gradient&){}
void web_page::draw_conic_gradient(DC,const Layer&,const Layer::conic_gradient&){}
void web_page::draw_borders(DC,const lh::borders&,const Box&,bool){}
void web_page::transform_text(Str&,lh::text_transform){}
void web_page::set_clip(const Box&,const lh::border_radiuses&){}
void web_page::del_clip(){}
int main(){
#include "motion.inc"
 web_history h;wstring s;
 h.url_opened(L"one");h.url_opened(L"two");assert(h.back(s)&&s==L"one");assert(h.forward(s)&&s==L"two");
 h.back(s);h.url_opened(L"three");assert(!h.canForward());
 cout<<"history OK"<<endl;
 string alert,request;
 Script js([&](string a,string b)->string{
   if(a=="alert")alert=b;
   if(a=="fetch"){request=b.substr(0,b.find(' '));return "1";}
   if(a=="error")cerr<<b<<endl;
   return "";
 });
 assert(js.error.empty());
 assert(js.send("init",R"HTML(<!doctype html><meta charset="utf-8"><title>Demo</title>
 <style>#go{display:block;width:174px;height:40px;padding:0;border:0}</style>
 <button id="go">Add</button><section><p class="a">Hello</p></section>
 <script>
 document.addEventListener('DOMContentLoaded',()=>document.title="Ready");
 document.getElementById('go').addEventListener('click',()=>{
   const p=document.querySelector('section > p.a');
   p.textContent='Работи';p.classList.add('ok');p.style.backgroundColor='green';
   const b=document.createElement('b');b.innerHTML='<i>42</i>';p.append(b);alert(p.textContent);
   setTimeout(()=>document.title='timer',16);
   fetch('/api').then(r=>r.json()).then(data=>p.dataset.answer=data.n);
 });
 </script>)HTML")=="ok");
 string code=js.send("next");assert(code[0]=='='&&js.eval(code.substr(1),"test"));js.send("ready");
 web_page page;
 page.layout(js.send("draw"));assert(page.m_caption=="Ready");
 auto e=page.m_doc->root()->select_one("#go");assert(e);
 auto box=e->get_placement();cout<<"button width "<<box.width<<endl;assert(box.width==174);
 int x=int(box.x)+12,y=int(box.y)+10;
 lh::position::vector boxes;
 page.m_doc->on_mouse_over(x,y,x,y,boxes);page.m_doc->on_lbutton_down(x,y,x,y,boxes);page.m_doc->on_lbutton_up(x,y,x,y,boxes);
 assert(!page.clicked.empty());js.send("click",page.clicked);
 assert(alert=="Работи42"&&!request.empty());js.send("response",request+" 200 {\"n\":7}");
 this_thread::sleep_for(chrono::milliseconds(25));js.send("tick");
 auto html=js.send("draw");
 assert(html.find("data-answer=\"7\"")!=string::npos && html.find("background-color:green")!=string::npos);
 page.layout(html);assert(page.m_caption=="timer");assert(page.m_doc->root()->select_one("p.ok i"));
 cout<<"HTML CSS click JS DOM alert timer fetch promise OK"<<endl;
 assert(!js.eval("while(true){}","limit"));
 assert(js.eval("document.title='alive'","recovery"));
 assert(js.send("draw").find("alive")!=string::npos);
 cout<<"interrupt and recovery OK"<<endl;

 auto read=[](string name){ifstream f("tests/"+name);assert(f);return string(istreambuf_iterator<char>(f),{});};
 for(int i=0;i<2;i++){
   string dialog;
   Script ctx([&](string op,string val)->string{
      if(op=="error")cerr<<val<<endl;
      if(op=="alert")dialog=val;
      return {};
   });
   assert(ctx.send("init",i?read("test.html"):home)=="ok");
   ctx.send("resize","800 600");
   while(true){
     auto cmd=ctx.send("next");if(cmd.empty())break;
     assert(ctx.eval(cmd[0]=='@'?read(cmd.substr(1)):cmd.substr(1),"sample"));
   }
   ctx.send("ready");
   web_page p;
   p.resolve=[](string,string ref){return ref;};
   if(i)p.styles["test.css"]=read("test.css");
   auto initial=ctx.send("draw");p.layout(initial);
   assert(ctx.error.empty());
   auto btn=p.m_doc->root()->select_one(i?"#run":"#count");assert(btn);
   auto b=btn->get_placement();
   cout<<"Sample "<<i<<" button "<<b.x<<" "<<b.y<<" "<<b.width<<"x"<<b.height<<endl;
   assert(b.width>10&&b.height>5);
   if(i){assert(dialog=="JavaScript работи!");assert(initial.find("Външен скрипт OK")!=string::npos);assert(b.width>=196);}
   int x=int(b.x+b.width/2),y=int(b.y+b.height/2);
   p.m_doc->on_mouse_over(x,y,x,y,boxes);p.m_doc->on_lbutton_down(x,y,x,y,boxes);p.m_doc->on_lbutton_up(x,y,x,y,boxes);
   assert(!p.clicked.empty());ctx.send("click",p.clicked);
   auto after=ctx.send("draw");
   assert(after.find(i?"Клик OK":">1</span>")!=string::npos);
   if(i){
      ctx.send("click",p.m_doc->root()->select_one("#field")->get_attr("data-lb"));
      ctx.send("key","Я");assert(ctx.send("draw").find(" Я</span>")!=string::npos);
      this_thread::sleep_for(chrono::milliseconds(225));ctx.send("tick");
      assert(ctx.send("draw").find("Таймер OK")!=string::npos);
   }
   for(int j=0;j<100;j++)p.layout(after);
   cout<<(i?"External CSS + JS + input":"Start page")<<" + 100 reflows OK"<<endl;
 }
}
