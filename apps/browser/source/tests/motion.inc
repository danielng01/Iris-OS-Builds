{
 web_page page;
 vector<string> commands;
 Script js([&](string op,string data)->string{
   if(op=="error")cerr<<data<<endl;
   if(op=="canvas"){commands.push_back(data);if(data.find(" read ")!=string::npos)return "0a141eff";}
   if(op=="effect")page.effects.update(data);
   return {};
 });
 assert(js.send("init",R"HTML(<!doctype html>
 <style>
 #board{display:block;width:200px}
 #tile{width:80px;height:20px;animation:travel 1s linear 100ms 2 alternate both}
 @keyframes travel{
   from{transform:translateX(0px);opacity:0}
   50%{transform:translateX(50px);opacity:.5}
   to{transform:translateX(100px);opacity:1}
 }
 </style>
 <canvas id="board" width="100" height="60">fallback</canvas>
 <canvas id="blank"></canvas><div id="tile"></div><div id="bar"></div>
 )HTML")=="ok");
 assert(js.eval(R"JS(
 const ctx=board.getContext('2d');
 function check(x){if(!x)throw Error('check failed')}
 check(board instanceof HTMLCanvasElement&&ctx===board.getContext('2d')&&!board.getContext('webgl'));
 check(blank.width===300&&blank.height===150);
 check(document.createElement('canvas').getContext('2d') instanceof CanvasRenderingContext2D);
 ctx.fillStyle='red';ctx.save();ctx.translate(5,6);ctx.fillRect(1,2,3,4);ctx.restore();
 check(ctx.getTransform().e===0);
 ctx.beginPath();ctx.arc(10,10,5,0,Math.PI*2);ctx.stroke();
 check(ctx.getImageData(1,2,1,1).data.join()==='10,20,30,255');
 const events=[];
 for(const type of ['animationstart','animationiteration','animationend'])
   tile.addEventListener(type,e=>events.push(e.type+':'+e.elapsedTime));
 )JS","canvas"));
 assert(commands.size()==3);
 assert(js.eval(R"JS(
    ctx.save();ctx.beginPath();ctx.roundRect(0,0,30,30,4);ctx.clip();ctx.fillRect(0,0,40,40);
    ctx.restore();ctx.fillRect(1,1,1,1);
 )JS","clip"));
 assert(commands[3].find(" clipped 1 fill ")!=string::npos&&commands[3].find("0 M 4 0")!=string::npos);
 assert(commands[4].find("clipped")==string::npos);
 assert(commands[0].find(" fill 1 0 4294901760 0 butt miter 0 0 6 8 9 8 9 12 6 12")!=string::npos);
 assert(commands[1].find("M 15 10 C ")!=string::npos);
 auto initial=js.send("draw","0");
 assert(initial.find("fallback")==string::npos);
 page.layout(initial);
 auto board=page.m_doc->root()->select_one("canvas#board");
 assert(board&&board->is_replaced());
 auto b=board->get_placement();
 cout<<"canvas "<<b.width<<"x"<<b.height<<endl;
 assert(b.width==200&&b.height==120);
 auto blank=page.m_doc->root()->select_one("#blank")->get_placement();
 assert(blank.width==300&&blank.height==150);
 auto id=string(board->get_attr("data-lb"));
 page.effects.update(id+" 0.75 1 0 0 1 12 0 0 0 0 0 0.5 0 0.5 0");
 lh::position region(0,0,800,600);
 page.m_doc->draw(0,0,0,&region);
 assert(paintedImages.size()==2&&paintedImages[0].first=="lb-canvas:"+id);
 assert(paintedImages[0].second.e==12&&paintedImages[0].second.alpha==.75f);
 assert(paintedImages[1].second.e==0&&paintedImages[1].second.alpha==1);
 page.effects.update(id);
 auto tile=page.m_doc->root()->select_one("#tile");
 auto effect=[&](float x,float alpha){
   bool pushed=page.effects.push(tile->get_attr("data-lb"),tile->get_placement());
   assert(abs(page.effects.current.e-x)<.01f);
   assert(abs(page.effects.current.alpha-alpha)<.01f);
   if(pushed)page.effects.pop();
 };
 effect(0,0);
 assert(js.send("draw","600").empty());effect(50,.5f);
 assert(js.eval("ctx.clearRect(0,0,100,60);tile.style.animationPlayState='paused'","pause"));
 js.send("draw","600");js.send("draw","1600");effect(50,.5f);
 assert(js.eval("tile.style.animationPlayState='running'","resume"));
 js.send("draw","1600");js.send("draw","2350");effect(75,.75f);
 js.send("draw","3100");effect(0,0);
 assert(js.eval("check(events.join()==='animationstart:0,animationiteration:1,animationend:2')","events"));
 assert(js.eval("board.width=board.width;check(ctx.fillStyle==='#000000')","resize"));
 assert(commands.back().find(" reset")!=string::npos);
 js.send("sheet",R"CSS(external.css
 @keyframes grow{from{width:10px;background-color:#000}to{width:110px;background-color:#fff}}
 #bar{animation-name:grow;animation-duration:1000ms;animation-timing-function:linear;animation-fill-mode:forwards}
 )CSS");
 js.send("draw","3200");
 auto midway=js.send("draw","3700");
 assert(midway.find("width:60px")!=string::npos&&midway.find("rgba(128,128,128,1)")!=string::npos);
 page.layout(midway);
 assert(page.m_doc->root()->select_one("#bar")->get_placement().width==60);
 assert(js.send("draw","4200").find("width:110px")!=string::npos);
 assert(js.send("draw","4500").empty());
 assert(js.eval("let frame=-1;requestAnimationFrame(t=>{frame=t;ctx.fillRect(0,0,1,1)})","raf"));
 this_thread::sleep_for(chrono::milliseconds(25));js.send("tick");
 assert(js.eval("check(frame>=0&&frame<=performance.now())","raf clock"));
 assert(js.send("draw","4600").empty());
 assert(js.error.empty());
 cout<<"Canvas commands + intrinsic layout + animation timing, pause, events, external styles and rAF OK"<<endl;
}
{
 ifstream stream("tests/canvas-animations.html");assert(stream);
 string demo(istreambuf_iterator<char>(stream),{});
 web_page page;
 int calls=0;
 Script js([&](string op,string data)->string{
   if(op=="error")cerr<<data<<endl;
   if(op=="canvas")++calls;
   if(op=="effect")page.effects.update(data);
   return {};
 });
 assert(js.send("init",demo)=="ok");
 assert(js.eval(js.send("next").substr(1),"demo"));js.send("ready");
 page.layout(js.send("draw","0"));assert(calls==9);
 assert(js.send("draw","1200").empty());
 auto marker=page.m_doc->root()->select_one("#marker");assert(marker);
 auto b=marker->get_placement();
 assert(page.effects.push(marker->get_attr("data-lb"),b));
 assert(abs(page.effects.current.a+1)<.01f);
 assert(abs(page.effects.current.e-2*b.x-b.width-330)<.01f);
 page.effects.pop();
 auto play=page.m_doc->root()->select_one("#play");assert(play);
 js.send("click",play->get_attr("data-lb"));
 assert(js.send("draw","1200").find(">Resume</button>")!=string::npos);
 this_thread::sleep_for(chrono::milliseconds(30));js.send("tick");assert(calls==9);
 js.send("click",play->get_attr("data-lb"));
 this_thread::sleep_for(chrono::milliseconds(30));js.send("tick");assert(calls==18);
 assert(js.error.empty());
 cout<<"Wave lab demo, paint effects and pause/resume OK"<<endl;
}
