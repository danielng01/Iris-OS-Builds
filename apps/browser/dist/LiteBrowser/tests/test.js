document.addEventListener('DOMContentLoaded',()=>{
  const result=document.querySelector('#result');
  result.textContent+=' / Външен скрипт OK';
  document.getElementById('run').onclick=()=>{
    result.textContent='Клик OK';
    result.style.backgroundColor='#ffe29e';
    setTimeout(()=>result.textContent+=' / Таймер OK',200);
  };
  document.getElementById('field').oninput=e=>document.getElementById('copy').textContent=' '+e.target.value;
  alert('JavaScript работи!');
});
