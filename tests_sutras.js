const fs=require('fs'),assert=require('assert'),cp=require('child_process'),{JSDOM,VirtualConsole}=require('jsdom');
let n=0;const check=(name,fn)=>{fn();n++;console.log('✓ '+name)},sleep=ms=>new Promise(r=>setTimeout(r,ms));
 function browser(html,saved={},url='https://nevergiveup0618.github.io/yangong-beisong/'){
 const errors=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
 const dom=new JSDOM(html.replace(/<script\b[^>]*src=[^>]*>[\s\S]*?<\/script>/g,''),{url,runScripts:'dangerously',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){w._scrollCalls=[];w.scrollTo=(a,b)=>{w._scrollCalls.push(typeof a==='object'?a:{top:b})};w.HTMLElement.prototype.scrollIntoView=function(opts){this.dataset.scrolled='yes';this.dataset.scrollBlock=opts&&opts.block||''};w.Audio=function(){this.src='';this.playbackRate=1;this.paused=true;this.play=()=>{this.paused=false;return Promise.resolve()};this.pause=()=>{this.paused=true}};for(const[k,v]of Object.entries(saved))w.localStorage.setItem(k,v)}});
 return {dom,w:dom.window,doc:dom.window.document,errors};
}
(async()=>{
 const html=fs.readFileSync('index.html','utf8'),old=browser(cp.execFileSync('git',['show','1d0a99e:index.html'],{encoding:'utf8'}));
 let b=browser(html),{w,doc}=b;
 w.eval(fs.readFileSync('sutras/data.js','utf8'));w.eval(fs.readFileSync('sutras/audio-manifest.js','utf8'));w.eval(fs.readFileSync('sutras/app.js','utf8'));w.eval(fs.readFileSync('books/audio-manifest.js','utf8'));w.eval(fs.readFileSync('books/player.js','utf8'));await sleep(50);
 check('原五本书/口诀/24山助记数据逐项未变',()=>{for(const name of ['RAW','DEFAULT_KJ','DG','DG_CODE','DG_GROUPS'])assert.equal(w.eval('JSON.stringify('+name+')'),old.w.eval('JSON.stringify('+name+')'),name)});old.dom.window.close();
 check('新增经文模块默认折叠，六篇按顺序均有阅读入口',()=>{assert(!doc.querySelector('#mod-sutras').classList.contains('open'));assert.deepEqual([...doc.querySelectorAll('[data-open-sutra]')].map(x=>x.dataset.openSutra),['yaowang','amituo','lengyan','wenshu','xinjing','dabei']);assert(html.includes('<span class="mod-count">6篇</span>'))});
 const data=w.YANGONG_SUTRAS;
 for(const id of ['yaowang','amituo']){
  doc.querySelector('[data-open-sutra="'+id+'"]').click();await sleep(30);
  const book=data.books.find(x=>x.id===id),expected=book.blocks.map(x=>x.text||x.lines.join('')).join('');
  check(id+'：全文所有字逐一保留、自然段排版且可回首页',()=>{assert(doc.getElementById('psutra').classList.contains('active'));assert.equal(doc.querySelector('.sutra-text').textContent,expected);assert.equal(doc.querySelectorAll('.sutra-sentence, .sutra-paragraph br').length,0);assert.equal(doc.querySelectorAll('.sutra-paragraph').length,id==='yaowang'?16:19);if(id==='amituo')assert(doc.querySelector('.sutra-paragraph').textContent.startsWith('如是我闻：一时'));assert(doc.querySelectorAll('.sutra-verse>span').length===(id==='yaowang'?6:0));assert(doc.querySelector('.sutra-source a').href===book.source.url);assert(doc.querySelector('.sutra-footer').textContent.includes('全文终'))});
  w.closeSutra();await sleep(30);assert(doc.getElementById('ph').classList.contains('active'));
 }
 for(const id of ['wenshu','xinjing']){
  w.openSutra(id);await sleep(30);const book=data.books.find(x=>x.id===id);
  check(id+'：节选首尾、偈颂及心经全文原样显示',()=>{assert.equal(doc.querySelector('.sutra-text').textContent,book.blocks.map(x=>x.text||x.lines.join('')).join(''));assert.equal(doc.querySelectorAll('.sutra-verse>span').length,id==='wenshu'?122:1);assert(!doc.querySelector('ruby'));assert(doc.querySelector('.sutra-footer').textContent.includes(id==='wenshu'?'节选终':'全文终'))});
 }
 w.openSutra('dabei');await sleep(30);
 check('大悲咒84句415字音完整、无楞严咒分会标签且开关可用',()=>{assert.equal(doc.querySelectorAll('.sutra-mantra-line').length,84);assert.equal(doc.querySelectorAll('ruby').length,415);assert(!doc.querySelector('#sutra-section-select'));assert(doc.querySelector('.sutra-heading').textContent.includes('84句'));assert(!doc.querySelector('.sutra-heading').textContent.includes('427'));for(const line of data.books.find(b=>b.id==='dabei').sections[0].lines){const rs=[...doc.querySelectorAll('#sutra-line-'+line.n+' ruby')];assert.equal(rs.map(r=>r.firstChild.textContent).join(''),line.text);assert.deepEqual(rs.map(r=>r.querySelector('rt').textContent),Array.from(line.pinyin))}assert(doc.querySelectorAll('ruby.sutra-repeat').length>0);doc.getElementById('sutra-pinyin').click();assert(doc.querySelector('.sutra-text').classList.contains('hide-pinyin'));doc.getElementById('sutra-pinyin').click();doc.getElementById('sutra-repeat').click();assert(doc.querySelector('.sutra-text').classList.contains('hide-repeats'));doc.getElementById('sutra-repeat').click()});
 w.openSutra('lengyan');await sleep(30);
 check('楞严咒五会427句齐全，每句单独一行',()=>{assert.equal(doc.querySelectorAll('.sutra-mantra-section').length,5);assert.equal(doc.querySelectorAll('.sutra-mantra-line').length,427);assert(doc.getElementById('sutra-line-1'));assert(doc.getElementById('sutra-line-427'))});
 check('2620个字与2620个注音一一对应，无自动猜音',()=>{assert.equal(doc.querySelectorAll('.sutra-text ruby').length,2620);for(const s of data.books[2].sections)for(const line of s.lines){const rs=[...doc.querySelectorAll('#sutra-line-'+line.n+' ruby')];assert.equal(rs.map(r=>r.firstChild.textContent).join(''),line.text);assert.deepEqual(rs.map(r=>r.querySelector('rt').textContent),Array.from(line.pinyin))}});
 check('重复词句按文字标红，含局部重复与句内叠词，不把全部字染红',()=>{const red=doc.querySelectorAll('ruby.sutra-repeat');assert(red.length>100&&red.length<2000);for(const n of [16,20,24,280])assert.equal(doc.querySelectorAll('#sutra-line-'+n+' ruby.sutra-repeat').length,doc.querySelectorAll('#sutra-line-'+n+' ruby').length);assert(doc.querySelector('#sutra-line-1 .sutra-repeat'));assert(doc.querySelectorAll('#sutra-line-179 ruby.sutra-repeat').length<doc.querySelectorAll('#sutra-line-179 ruby').length)});
 check('标红可关闭再开启且不改字音正文',()=>{doc.getElementById('sutra-repeat').click();assert(doc.querySelector('.sutra-text').classList.contains('hide-repeats'));assert.equal(doc.getElementById('sutra-repeat').getAttribute('aria-pressed'),'false');doc.getElementById('sutra-repeat').click();assert(!doc.querySelector('.sutra-text').classList.contains('hide-repeats'));assert.equal(doc.querySelectorAll('ruby').length,2620)});
 check('注音可隐藏再显示，文字始终完整',()=>{doc.getElementById('sutra-pinyin').click();assert(doc.querySelector('.sutra-text').classList.contains('hide-pinyin'));assert.equal(doc.getElementById('sutra-pinyin').getAttribute('aria-pressed'),'false');doc.getElementById('sutra-pinyin').click();assert(!doc.querySelector('.sutra-text').classList.contains('hide-pinyin'))});
 const jump=doc.getElementById('sutra-section-select');jump.value='4';jump.dispatchEvent(new w.Event('change'));await sleep(70);
 check('五会跳转到相应标题，篇目切换不混正文',()=>{const sel=doc.getElementById('sutra-section-select');sel.value='4';assert.equal(doc.getElementById('sutra-section-4').dataset.scrolled,'yes');const book=doc.getElementById('sutra-book-select');book.value='amituo';book.dispatchEvent(new w.Event('change'));assert(doc.querySelector('h1').textContent.includes('阿弥陀经'));assert(!doc.querySelector('ruby'))});
 check('纯阅读不修改练习成绩、口诀和自定义数据',()=>{assert.equal(w.localStorage.getItem('yangpu'),null);assert.equal(w.localStorage.getItem('yangpu_kj'),null);assert(JSON.parse(w.localStorage.getItem('yangpu_sutra_reader_v1')).last==='amituo')});
 check('六篇自然人声MP3齐全且朗读控制/点段起读可用',()=>{
  const man=w.YANGONG_SUTRA_AUDIO;assert.deepEqual(Object.keys(man),['yaowang','amituo','lengyan','wenshu','xinjing','dabei']);
  let cnt=0;for(const k of Object.keys(man))for(const t of man[k]){assert(fs.statSync('sutras/audio/'+t.file).size>1000,'empty mp3: '+t.file);cnt++}
  assert.equal(cnt,88);
  w.openSutra('amituo');
  doc.getElementById('sutra-play').click();
  assert(doc.getElementById('sutra-audio-status').textContent.includes('朗读中'));
  assert(!doc.getElementById('sutra-stop').hidden);
  assert(doc.getElementById('sutra-block-0').classList.contains('sutra-playing'));
  doc.getElementById('sutra-block-2').click();
  assert(doc.getElementById('sutra-block-2').classList.contains('sutra-playing'));
  assert.equal(doc.getElementById('sutra-block-2').dataset.scrollBlock,'center');
  doc.getElementById('sutra-play').click();
  assert(doc.getElementById('sutra-audio-status').textContent.includes('已暂停'));
  doc.getElementById('sutra-stop').click();
  assert(doc.getElementById('sutra-stop').hidden);
  assert.equal(doc.querySelectorAll('.sutra-playing').length,0);
 });
 check('五篇风水原文MP3齐全且朗读控制/点段起读可用',()=>{
  const bm=w.YANGONG_BOOK_AUDIO;assert.deepEqual(Object.keys(bm),['yangzhai','yinzhai','zhimi','batiao','sanbailiushi']);
  let bcnt=0;for(const k of Object.keys(bm))for(const t of bm[k]){assert(fs.statSync('books/audio/'+t.file).size>1000,'empty mp3: '+t.file);bcnt++}
  assert.equal(bcnt,58);
  w.openBook('yangzhai');
  doc.getElementById('book-play').click();
  assert(doc.getElementById('book-audio-status').textContent.includes('朗读中'));
  assert(!doc.getElementById('book-stop').hidden);
  doc.querySelectorAll('#pread-body > div')[10].click();
  assert(doc.querySelectorAll('#pread-body > div')[10].classList.contains('sutra-playing'));
  assert.equal(doc.querySelectorAll('#pread-body > div')[5].dataset.scrollBlock,'center');
  doc.getElementById('book-stop').click();
  assert(doc.getElementById('book-stop').hidden);
  assert.equal(doc.querySelectorAll('#pread-body .sutra-playing').length,0);
 });
 check('新旧页面运行均无脚本异常',()=>assert.deepEqual(b.errors,[]));
 b.dom.window.close();b=browser(html,{'yangpu':'{"keep":true}','yangpu_kj':'[{"custom":"原样"}]','yangpu_sutra_reader_v1':'{bad'},'https://nevergiveup0618.github.io/yangong-beisong/#sutra/lengyan');w=b.w;doc=b.doc;w.eval(fs.readFileSync('sutras/data.js','utf8'));w.eval(fs.readFileSync('sutras/app.js','utf8'));await sleep(30);
 check('直链可打开注音全文，损坏阅读位置不影响旧个人数据',()=>{assert.equal(doc.querySelectorAll('.sutra-mantra-line').length,427);assert.equal(w.localStorage.getItem('yangpu'),'{"keep":true}');assert.equal(w.localStorage.getItem('yangpu_kj'),'[{"custom":"原样"}]')});
 b.dom.window.close();console.log('通过 '+n+' 项经文读诵及旧内容保护检查');
})().catch(e=>{console.error(e);process.exitCode=1});
