#pragma once
static constexpr char home[]=R"HOME(<!doctype html>
<html lang="bg"><head><meta charset="utf-8"><title>Нов раздел</title>
<style>
body{background:#f4f6fb;color:#142142;font:16px 'Segoe UI';margin:0}
main{display:block;max-width:740px;margin:58px auto;padding:0 28px}
.brand{color:#3155ba;font-size:15px;font-weight:bold}
h1{font-size:44px;margin:17px 0 8px}p{line-height:1.55;color:#526282;margin:8px 0 24px}
.box{padding:25px 28px;background:#fff;border-radius:14px;border:1px solid #dfe4f1;margin:18px 0}
a,button{display:inline-block;font-size:15px;text-decoration:none;padding:11px 17px;margin:4px 5px 4px 0;border-radius:8px}
a{background:#e8eefc;color:#2047a7}a:hover{background:#d7e3ff}
button{color:white;background:#2959cb;border:0;cursor:pointer}button:hover{background:#183c95}
#value{font-size:23px;font-weight:bold;margin-left:12px}
h2{font-size:21px;margin:0 0 8px}.help{font-size:14px}
</style></head><body><main>
<div class="brand">LITEBROWSER &nbsp; / &nbsp; 01</div>
<h1>Накъде днес?</h1>
<p>Въведи адрес или дума за търсене в полето горе.</p>
<a href="https://example.com/">Example</a>
<a href="https://litehtml.com/">litehtml</a>
<a href="https://bg.wikipedia.org/">Уикипедия</a>
<div class="box"><h2>Тест на JavaScript</h2>
<p id="info">Зареждане…</p>
<button id="count">Добави 1</button>
<button onclick="alert('JavaScript работи!')">Покажи alert</button>
<span id="value">0</span></div>
<p class="help">Ctrl + L &nbsp; Адрес &nbsp;&nbsp; Ctrl + O &nbsp; Локален файл &nbsp;&nbsp; F5 &nbsp; Презареждане</p>
</main><script>
document.getElementById('info').textContent='JavaScript работи. Натисни бутон, за да провериш събитията.';
let total=0;
document.getElementById('count').onclick=()=>document.getElementById('value').textContent=++total;
</script></body></html>)HOME";
