/* Isolated browser review of the published payload shape. Never sends real contacts. */
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { existsSync, readFileSync, writeFileSync } = require('node:fs');
const { createServer } = require('node:http');
const path = require('node:path');
const { createRequire } = require('node:module');
const site = path.resolve(__dirname, '../site');
const qaRequire = process.env.RECOMECO_QA_MODULES ? createRequire(path.join(process.env.RECOMECO_QA_MODULES, 'package.json')) : require;
const { chromium } = qaRequire('playwright-core');
const axePath = qaRequire.resolve('axe-core/axe.min.js');
const baseline = process.argv.includes('--baseline');
const reportPath = process.argv.find(a => a.startsWith('--report='))?.slice(9);
const testResults = [];
// Every canonical URL in the sitemap gets the same design and accessibility review.
const htmlPages = [...readFileSync(path.join(site, 'sitemap.xml'), 'utf8').matchAll(/<loc>https:\/\/www\.alphamercurymentory\.com\.br(\/[^<]*)<\/loc>/g)].map(m => m[1]);
assert.equal(htmlPages[0], '/');
const workbookRoutes = [['orcamento','budget'],['dividas','debts'],['prioridades','priority'],['capacidade','capacity'],['roteiro','script'],['propostas','proposals'],['validacao','validation'],['acordos','agreements'],['imprevistos','emergency'],['futuro','future']];
const assets = ['guias.css', 'favicon.svg', 'logo-plantinha.svg', 'social-recomeco.jpg', 'apple-touch-icon.png', 'favicon.ico'];
const types = { '.html':'text/html; charset=utf-8', '.css':'text/css; charset=utf-8', '.svg':'image/svg+xml', '.jpg':'image/jpeg', '.ico':'image/x-icon', '.png':'image/png' };
const source = readFileSync(path.join(site,'index.html'),'utf8');
const hashes = [...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m => `'sha256-${createHash('sha256').update(m[1]).digest('base64')}'`);
assert.equal(hashes.length, 3);
const csp = `default-src 'self'; script-src ${hashes.join(' ')}; script-src-attr 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`;

function runPreview() {
  const payload = new Map([...htmlPages.map(route => `${route.slice(1)}index.html`), '404.html', ...assets.map(asset => `assets/${asset}`)].map(file => [file, file === 'index.html' ? Buffer.from(source) : readFileSync(path.join(site, file))]));
  return createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://local.invalid').pathname;
    const reply = (status, type, data) => {
      res.writeHead(status, { 'Content-Type': type, 'Content-Security-Policy': csp, 'Cache-Control': 'no-store' });
      res.end(req.method === 'HEAD' ? undefined : data);
    };
    if (req.method === 'POST' && pathname === '/api/waitlist') {
      const chunks = [];
      let size = 0;
      for await (const chunk of req) { size += chunk.length; if (size > 4096) return reply(413, 'application/json', '{}'); chunks.push(chunk); }
      const payload = JSON.parse(Buffer.concat(chunks));
      if (payload.email === 'ok@example.test' && payload.consent) reply(200,'application/json','{"ok":true,"message":"Interesse registrado (simulado)."}');
      else reply(422,'application/json','{"ok":false,"message":"Falha simulada. Confira os dados e tente novamente."}');
      return;
    }
    if (req.method !== 'GET' && req.method !== 'HEAD') return reply(405,'text/plain','');
    let file = htmlPages.includes(pathname) ? `${pathname.slice(1)}index.html` : assets.includes(pathname.slice(1)) ? `assets/${pathname.slice(1)}` : null;
    reply(file ? 200 : 404, types[path.extname(file || '404.html')], payload.get(file || '404.html'));
  });
}

async function check(id, detail, work) {
  try {
    testResults.push({ id, detail, status: 'pass', observed: await work() });
  } catch (e) {
    testResults.push({ id, detail, status: 'fail', observed: String(e.message).split('\n').slice(0,3).join(' ') });
  }
}

async function state(page, route) { await page.goto(route, {waitUntil:'domcontentloaded'}); await page.evaluate(() => document.fonts.ready); }
const tap = (page, label) => page.getByRole('button', {name: label, exact:true});

async function main(){
  const preview = runPreview();
  await new Promise(resolve => preview.listen(0,'127.0.0.1',resolve));
  const baseURL = `http://127.0.0.1:${preview.address().port}`;
  const executablePath = process.env.RECOMECO_CHROME || ['C:/Program Files/Google/Chrome/Application/chrome.exe','/usr/bin/google-chrome','/usr/bin/chromium'].find(existsSync);
  const browser = await chromium.launch({executablePath, headless:true});
  try {
    const context = await browser.newContext({baseURL, reducedMotion:'reduce'});
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));

    await check('layout','Sem transbordo nas cinco rotas e 404, de 320 a 1440 px',async()=>{
      let count=0;
      for(const width of [320,360,375,390,680,681,768,820,979,980,1024,1280,1440]) {
        await page.setViewportSize({width,height:900});
        for(const route of ['/#inicio',...htmlPages.slice(1),'/__404_design__']) {
          await state(page,route);
          const metrics = await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth}));
          assert(metrics.scroll <= metrics.client + 1,`${width} px, ${route}: ${JSON.stringify(metrics)}`);
          count++;
        }
      }
      return count+' combinações';
    });

    await check('hero','Ação e preço no primeiro quadro móvel; capa íntegra no desktop',async()=>{
      const measured=[];
      for(const [width,height] of [[320,568],[360,740],[390,844],[1280,768]]){
        await page.setViewportSize({width,height}); await state(page,'/#inicio');
        const m=await page.evaluate(async()=>{
          const box=s=>document.querySelector(s).getBoundingClientRect();
          const image=document.querySelector('.cover-shell img');
          await image.decode();
          const round=Math.round;
          return {h1:round(box('h1').top),header:round(box('.site-header').bottom),cta:round(box('[data-checkout="hero"]').bottom),
            sample:round(box('.hero [data-open-sample]').bottom),price:round(box('.hero .purchase-note').bottom),
            cover:round(box('.cover-shell').top),coverBottom:round(box('.cover-shell').bottom),ratio:box('.cover-shell img').width/box('.cover-shell img').height,
            editorial:image.hasAttribute('data-hero-cover'),images:document.querySelectorAll('.hero img').length,
            brandEnd:round(box('.header-inner .brand strong').right),
            headerBuyStart:round(box('.header-inner .mobile-buy').left)};
        });
        measured.push({width,height,...m});
        assert(m.h1>=m.header,`H1 oculto pelo cabeçalho em ${width}`);
        assert(m.cta<=height,`CTA fora do primeiro quadro em ${width}`);
        if(!baseline) {
          assert(m.price<=height && m.sample<=height,`Preço ou trecho fora do primeiro quadro em ${width}`);
          assert(m.editorial && m.images===1,`A abertura deve exibir apenas a capa editorial em ${width}`);
          assert(Math.abs(m.ratio-2/3)<.01,`Capa distorcida em ${width}`);
          if(width<=390) assert(m.brandEnd<=m.headerBuyStart,`A compra do cabeçalho cobre a marca em ${width}`);
          if(width<760) assert(m.cover>=m.price,`Capa aparece antes da oferta em ${width}`);
          else assert(m.coverBottom<=height,`Capa fora do primeiro quadro em ${width}`);
        }
      }
      return measured;
    });

    await check('menu','Menu móvel acessível por teclado, Escape e retorno de foco',async()=>{
      await page.setViewportSize({width:390,height:844});await state(page,'/#inicio');
      const menu=page.locator('#menuButton');await menu.press('Enter');
      assert.equal(await menu.getAttribute('aria-expanded'),'true');
      assert(await page.getByRole('navigation',{name:'Navegação principal'}).isVisible());
      await page.keyboard.press('Tab');await page.keyboard.press('Escape');
      assert.equal(await menu.getAttribute('aria-expanded'),'false');
      assert.equal(await page.evaluate(()=>document.activeElement.id),'menuButton');
      await page.keyboard.press('Shift+Tab');
      assert(await page.locator('.mobile-buy').evaluate(el=>document.activeElement===el));
      return 'abertura, Tab, Escape, foco';
    });

    await check('dialog','Exercício e amostra: fechamento, foco e próximos passos',async()=>{
      await page.setViewportSize({width:320,height:568});await state(page,'/#inicio');
      await page.locator('#menuButton').press('Enter');await page.locator('[data-open-quiz]').first().press('Enter');
      const exercise=page.locator('#quizDialog');
      assert(await exercise.isVisible());
      const close=exercise.locator('form[method="dialog"] button').first();
      assert((await close.boundingBox()).height>=44,'Alvo Fechar pequeno');
      await exercise.locator('[data-lesson="comparar"]').press('Enter');
      await exercise.locator('[data-lesson-answer="1"]').press('Enter');
      assert(await exercise.locator('#lessonBuy').isVisible());
      assert.match(await exercise.locator('#lessonFeedback').innerText(),/R\$ 50/);
      await exercise.locator('[data-quiz-stage="result"] [data-quiz-start]').press('Enter');
      await exercise.locator('[data-quiz-help]').press('Enter');
      assert(!await exercise.locator('[data-checkout]').isVisible());
      await page.keyboard.press('Escape');await exercise.waitFor({state:'hidden'});
      await page.waitForFunction(()=>!document.body.classList.contains('dialog-open') && document.activeElement.id==='menuButton');
      const sample=page.locator('.hero [data-open-sample]');await sample.press('Enter');
      await page.locator('#sampleDialog').waitFor({state:'visible'});
      await page.waitForFunction(()=>document.activeElement.id==='sampleTitle');
      await page.keyboard.press('Escape');await page.locator('#sampleDialog').waitFor({state:'hidden'});
      await page.waitForFunction(()=>document.activeElement.matches('.hero [data-open-sample]'));
      return 'exercício em 320 px, matemática, apoio sem compra, amostra e foco';
    });

    if(!baseline) {
      await check('lesson-paths','Quatro situações, oito escolhas e quatro explicações; compra opcional e foco em cada tela',async()=>{
        await page.setViewportSize({width:320,height:568});await state(page,'/');
        assert(!await page.locator('#quizDialog').isVisible(),'Diálogo abriu sem pedido');
        const origin=page.locator('.hero-quiz');
        let calls=0;
        const observe=req=>{if(['fetch','xhr','ping'].includes(req.resourceType())) calls++;};
        page.on('request',observe);
        const result=[];
        try {
          await origin.press('Enter');
          const quiz=page.locator('#quizDialog');
          for(const [topic,chapter,tool,guide] of [
            ['organizar',4,'#ferramenta-dividas','/guias/organizar-dividas/'],['negociar',7,'#ferramenta-roteiro','/guias/negociar-dividas/'],
            ['comparar',8,'#ferramenta-propostas','/guias/acordo-cabe-no-orcamento/'],['acompanhar',11,'#ferramenta-acordos','/guias/acordo-cabe-no-orcamento/#margem']
          ]) {
            const titles=new Set();
            for(const answer of ['0','1','explain']){
              await quiz.locator(`[data-lesson="${topic}"]`).press('Enter');
              assert.equal(await page.evaluate(()=>document.activeElement.id),'lessonCaseTitle');
              const choice=quiz.locator(`[data-lesson-answer="${answer}"]`);
              const selected=await choice.innerText();await choice.press('Enter');
              assert.equal(await page.evaluate(()=>document.activeElement.id),'lessonResultTitle');
              titles.add(await quiz.locator('#lessonResultTitle').innerText());
              assert.equal(await quiz.locator('#lessonSelection').isVisible(),answer!=='explain');
              if(answer!=='explain') assert.equal(await quiz.locator('#lessonSelected').innerText(),selected);
              const paths=await quiz.locator('.lesson-resources a').evaluateAll(a=>a.map(l=>l.getAttribute('href')));
              assert.deepEqual(new Set(paths),new Set([tool,guide,`#capitulo-${chapter}`]));
              assert.equal(await quiz.locator('#lessonBuy').isVisible(),answer==='1');
              await quiz.locator('[data-quiz-stage="result"] [data-quiz-start]').press('Enter');
            }
            assert.equal(titles.size,3,topic);
            result.push(topic);
          }
          await page.keyboard.press('Escape');
          await page.waitForFunction(()=>document.activeElement.matches('.hero-quiz'));
          assert.equal(calls,0);
          return result;
        } finally {page.off('request',observe);}
      });
      await check('deep-links','Dez entradas do caderno e retorno do exercício para o título visível',async()=>{
        const assertFocus = async id=>{
          await page.waitForFunction(id=>{const el=document.getElementById(id);const top=document.querySelector('#topo').getBoundingClientRect().bottom;const box=el?.getBoundingClientRect();return document.activeElement===el && box?.top>=top && box.bottom<=innerHeight;},id);
        };
        for(const [hash,tool] of workbookRoutes){
          await state(page,`/#ferramenta-${hash}`);await assertFocus(`tool-heading-${tool}`);
        }
        await state(page,'/');assert(!await page.locator('#caderno').evaluate(el=>el.open));
        await page.locator('.hero-quiz').press('Enter');
        await page.locator('[data-lesson="acompanhar"]').press('Enter');
        await page.locator('[data-lesson-answer="1"]').press('Enter');
        await page.locator('#lessonFree').press('Enter');
        await page.waitForURL('**/#ferramenta-acordos');
        await assertFocus('tool-heading-agreements');
        await state(page,'/');await page.evaluate(()=>localStorage.clear());await state(page,'/');
        const promoLanded = tool => page.waitForFunction(tool=>{const bar=[document.querySelector('#toolSwitcher'),document.querySelector('.tool-select-field')].find(el=>el.offsetParent!==null);const top=document.querySelector('#topo').getBoundingClientRect().bottom;const box=bar.getBoundingClientRect();return document.querySelector('#caderno').open && document.querySelector('#toolSelect').value===tool && box.top>=top && box.top<innerHeight/2;},tool);
        await page.locator('.tools-promo-art').click({force:true});
        await page.waitForURL('**/#ferramenta-orcamento');await promoLanded('budget');
        for(const [hash,tool] of workbookRoutes){
          await state(page,'/');
          await page.locator(`.tools-promo-list a[href="#ferramenta-${hash}"]`).click();
          await page.waitForURL(`**/#ferramenta-${hash}`);await promoLanded(tool);
        }
        return 'rotas diretas, exercício → acordos, cartão da home → orçamento e cada ferramenta do cartão → sua aba';
      });
      await check('disclosure','Capítulos, FAQ e aviso de privacidade funcionam pelo teclado',async()=>{
        await state(page,'/#livro');
        for(const [id,selector,count] of [['chapterToggleAll','.chapter-list details',12],['faqToggleAll','.faq-group details',9]]) {
          const toggle=page.locator('#'+id); await toggle.press('Enter');
          assert.equal(await page.locator(selector+'[open]').count(),count);
          await toggle.press('Enter');assert.equal(await page.locator(selector+'[open]').count(),0);
        }
        await state(page,'/#lista-espera');
        await page.locator('#waitlistName').fill('Valor preservado');
        await page.locator('.waitlist-consent a').press('Enter');
        assert(await page.locator('#privacidade').evaluate(el=>el.open&&document.activeElement===el.querySelector('summary')));
        assert.equal(await page.locator('#waitlistName').inputValue(),'Valor preservado');
        return '12 capítulos, 9 dúvidas e foco no aviso de privacidade';
      });
      await check('reading-system','Guias e home usam as mesmas fontes; 404 mantém status real',async()=>{
        for(const route of ['/',...htmlPages.slice(1),'/__404_design__']){
          const response=await page.goto(route);assert.equal(response.status(),route.endsWith('__')?404:200);
          assert(await page.evaluate(async()=>{await document.fonts.ready;return document.fonts.check('500 24px Newsreader','RECOMEÇO')&&document.fonts.check('400 16px Manrope','Negociação')&&[...document.fonts].filter(x=>x.status==='loaded').length===2;}),route);
          assert(await page.locator('body > footer').getByText(/Primeira edição digital/).isVisible(),route);
        }
        return 'cinco canônicas, recuperação 404 e colofão comum';
      });
      await check('records','Adição, edição inválida, confirmação segura e foco no registro seguinte',async()=>{
        await page.setViewportSize({width:320,height:568});await state(page,'/#ferramenta-dividas');
        const form=page.locator('#debtForm');
        for(const creditor of ['Exemplo A','Exemplo B','Exemplo C']){
          await form.locator('[name="creditor"]').fill(creditor);
          await form.locator('[name="origin"]').fill('Cartão de teste');
          await form.locator('[name="balance"]').fill('123.45');
          for(const field of ['risk','cost','impact','negotiability']) await form.locator(`[name="${field}"]`).selectOption('2');
          await form.locator('[type="submit"]').press('Enter');
          await page.waitForFunction(name=>document.activeElement.getAttribute('aria-label')?.includes(`Editar dívida: ${name}`),creditor);
        }
        await page.getByRole('button',{name:'Editar dívida: Exemplo B',exact:true}).press('Enter');
        const edit=page.locator('#recordEditDialog');await edit.waitFor({state:'visible'});
        await page.waitForFunction(()=>document.activeElement.id==='record-creditor');
        await edit.locator('#record-balance').fill('-1');
        await edit.getByRole('button',{name:'Salvar alterações',exact:true}).press('Enter');
        assert(!await edit.locator('#record-balance').evaluate(e=>e.validity.valid));
        assert.equal(await edit.locator('#record-creditor').inputValue(),'Exemplo B');
        await edit.locator('#record-balance').fill('125.55');
        await edit.getByRole('button',{name:'Salvar alterações',exact:true}).press('Enter');
        await edit.waitFor({state:'hidden'});
        await page.waitForFunction(()=>document.activeElement.getAttribute('aria-label')==='Editar dívida: Exemplo B');
        assert.match(await page.locator('#toolStage').innerText(),/125,55/);

        const remove=page.getByRole('button',{name:'Remover dívida: Exemplo B',exact:true});
        await remove.press('Enter');
        await page.waitForFunction(()=>document.activeElement.id==='confirmCancel');
        assert.match(await page.locator('#confirmCopy').innerText(),/Exemplo B/);
        await page.keyboard.press('Escape');
        await page.waitForFunction(()=>document.activeElement.getAttribute('aria-label')==='Remover dívida: Exemplo B');
        assert.equal(await page.locator('[data-remove-debt]').count(),3);
        await remove.press('Enter');await page.locator('#confirmAction').press('Enter');
        await page.waitForFunction(()=>document.activeElement.getAttribute('aria-label')==='Remover dívida: Exemplo C');
        assert.equal(await page.locator('[data-remove-debt]').count(),2);
        assert.match(await page.locator('#workbookSave').textContent(),/Alterações salvas/);
        assert.match(await page.locator('#toastStatus').textContent(),/Exemplo B/);
        return '3 registros fictícios; decimal, cancelamento e remoção do registro intermediário';
      });
      await check('personal-plan','Plano e etapas: foco, tabelas, reflow e impressão local',async()=>{
        await state(page,'/#trilha');
        const module=page.locator('[data-module="1"]');await module.press('Enter');
        await page.waitForFunction(()=>document.activeElement.id==='moduleDialogTitle');
        await page.keyboard.press('Escape');await page.waitForFunction(()=>document.activeElement.dataset.module==='1');
        await page.locator('#openReport').press('Enter');
        await page.waitForFunction(()=>document.activeElement.id==='reportDialogTitle');
        const tables=await page.locator('#reportContent table').evaluateAll(tables=>tables.map(t=>({caption:t.caption?.textContent,head:[...t.querySelectorAll('th')].map(th=>th.scope),box:t.parentElement.clientWidth,scroll:t.parentElement.scrollWidth,tab:t.parentElement.getAttribute('tabindex'),comparison:t.classList.contains('report-table-comparison')})));
        assert(tables.length>=5&&tables.every(t=>t.caption&&t.head.every(scope=>['row','col'].includes(scope))));
        assert(tables.every(t=>t.comparison||t.scroll<=t.box+1),JSON.stringify(tables));
        assert(tables.some(t=>t.comparison&&t.scroll>t.box+1&&t.tab==='0'));
        await page.emulateMedia({media:'print'});
        assert.equal(await page.locator('.report-toolbar').evaluate(el=>getComputedStyle(el).display),'none');
        assert((await page.pdf({format:'A4'})).length>4096);
        await page.emulateMedia({media:'screen'});
        await page.keyboard.press('Escape');await page.waitForFunction(()=>document.activeElement.id==='openReport');
        return `${tables.length} tabelas com legenda, foco restaurado e PDF gerado em memória`;
      });
      await check('backup','Backup com confirmação, importação local e restauração da versão anterior',async()=>{
        await state(page,'/#progresso');
        await page.locator('#exportData').press('Enter');
        await page.waitForFunction(()=>document.activeElement.id==='confirmCancel');
        const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#confirmAction').press('Enter')]);
        assert.match(download.suggestedFilename(),/^backup-metodo-recomeco-\d{4}-\d{2}-\d{2}\.json$/);
        const chunks=[];
        for await(const chunk of await download.createReadStream()) chunks.push(chunk);
        const saved=JSON.parse(Buffer.concat(chunks));
        assert(saved.debts.some(item=>item.creditor==='Exemplo A'));
        saved.debts=[];
        await page.locator('#importData').setInputFiles({name:'backup-fixture.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
        await page.locator('#workbookConfirm').waitFor({state:'visible'});
        assert.match(await page.locator('#confirmCopy').innerText(),/0 dívida/);
        await page.locator('#confirmAction').press('Enter');
        await page.waitForFunction(()=>!document.getElementById('restoreImport').disabled);
        await page.locator('#restoreImport').press('Enter');
        await page.locator('#confirmAction').press('Enter');
        await page.waitForFunction(()=>document.getElementById('restoreImport').disabled);
        await page.locator('#toolSelect').selectOption('debts');
        assert(await page.getByRole('button',{name:'Editar dívida: Exemplo A',exact:true}).isVisible());
        return 'arquivo JSON simulado, prévia e recuperação do inventário';
      });
      await check('display-preferences','Cores do sistema, foco, disclosure e movimento reduzido',async()=>{
        await page.emulateMedia({forcedColors:'active',reducedMotion:'reduce'});
        try {
          await state(page,'/');
          const menu=page.locator('#menuButton');await menu.press('Enter');
          assert.equal(await menu.getAttribute('aria-expanded'),'true');
          const styles=await menu.evaluate(e=>({forced:matchMedia('(forced-colors: active)').matches,outline:parseFloat(getComputedStyle(e).outlineWidth),border:parseFloat(getComputedStyle(e).borderWidth),motion:getComputedStyle(document.documentElement).scrollBehavior}));
          assert(styles.forced&&styles.outline>=2&&styles.border>=1&&styles.motion==='auto',JSON.stringify(styles));
          await page.keyboard.press('Escape');
          return styles;
        } finally {await page.emulateMedia({forcedColors:'none',reducedMotion:'reduce'});}
      });
      await check('workbook-motion','O foco do caderno chega após a rolagem ou imediatamente com movimento reduzido',async()=>{
        for(const mode of ['no-preference','reduce']){
          await page.emulateMedia({reducedMotion:mode});
          await state(page,'/#guias');
          await page.evaluate(()=>{
            const summary=document.querySelector('#caderno > summary');
            summary.addEventListener('focus',()=>{summary.dataset.focusTop=String(summary.getBoundingClientRect().top);},{once:true});
          });
          await page.locator('.guide-caderno').press('Enter');
          const summary=page.locator('#caderno > summary');
          await page.waitForFunction(()=>document.activeElement.matches('#caderno > summary'));
          const y=Number(await summary.getAttribute('data-focus-top'));
          assert(y>=60&&y<300,`${mode}: foco recebido em y=${y}`);
        }
        return 'foco após scrollend e foco imediato com redução de movimento';
      });
    }

    await check('workbook','Caderno: dez ferramentas navegáveis e sem rolagem horizontal',async()=>{
      await page.setViewportSize({width:320,height:740});await state(page,'/#ferramentas');
      assert(await page.locator('#caderno').evaluate(el=>el.open));
      const select=page.locator('#toolSelect');
      const options=await select.locator('option').evaluateAll(els=>els.map(e=>e.value));
      assert.equal(options.length,10);
      for(const value of options){
        await select.selectOption(value);
        const stage=await page.locator('#toolStage').evaluate(el=>({width:el.clientWidth,scroll:el.scrollWidth}));
        assert(stage.scroll<=stage.width+1,`${value}: ${JSON.stringify(stage)}`);
      }
      return options;
    });

    await check('form','Campos, ajuda e estados de erro/sucesso na lista com fixture local',async()=>{
      await page.setViewportSize({width:390,height:844});await state(page,'/#lista-espera');
      const form=page.locator('#waitlistForm');const consent=form.locator('#waitlistConsent');
      assert(!await consent.isChecked());
      for(const id of ['waitlistName','waitlistEmail','waitlistWhatsapp']) {
        const info=await form.locator('#'+id).evaluate(el=>({size:parseFloat(getComputedStyle(el).fontSize),name:el.labels.length}));
        assert(info.name&&info.size>=16,`${id}: alvo ou tipo insuficiente`);
      }
      await form.locator('#waitlistName').fill('Teste isolado'); await form.locator('#waitlistEmail').fill('erro@example.test'); await form.locator('#waitlistWhatsapp').fill('11999999999'); await consent.check();
      await form.locator('[type="submit"]').click();
      await form.getByText('Falha simulada. Confira os dados e tente novamente.',{exact:true}).waitFor();
      assert(!await page.locator('#waitlistFollowup').isVisible());
      await form.locator('#waitlistEmail').fill('ok@example.test');await form.locator('[type="submit"]').click();
      await form.getByText('Interesse registrado (simulado).',{exact:true}).waitFor();
      assert(await page.locator('#waitlistFollowup').isVisible());assert(!await consent.isChecked());
      return 'sem coleta em produção; erro preserva e sucesso confirma';
    });

    await check('no-js','Leitura e compra sem JS; navegação sem gatilho inerte',async()=>{
      const ctx=await browser.newContext({baseURL,javaScriptEnabled:false,viewport:{width:320,height:568}});
      try {
        const p=await ctx.newPage();await p.goto('/#inicio');
        assert(await p.locator('[data-checkout="hero"]').isVisible());
        assert(!await p.locator('#quizDialog').isVisible());
        if(!baseline) {
          assert(!await p.locator('[data-open-quiz]').first().isVisible()); assert(await p.getByRole('link',{name:'Guias gratuitos',exact:true}).first().isVisible());
          for(const [slug] of workbookRoutes) {
            await p.goto(`/#ferramenta-${slug}`);
            assert(await p.locator(`#fallback-${slug}`).isVisible(),slug);
            assert(await p.locator(`#ferramenta-${slug} a`).isVisible(),slug);
          }
          await p.goto('/#caderno');await p.locator('#caderno > summary').press('Enter');
          assert.equal(await p.locator('#caderno noscript ol').nth(0).locator('li').count(),12);
          assert.equal(await p.locator('#caderno noscript ol').nth(1).locator('li').count(),10);
        }
        return 'HTML visível, checkout e guias por âncora';
      } finally {await ctx.close();}
    });

    await check('runtime','Sem exceções no JavaScript do fluxo comum',async()=>{assert.deepEqual(errors,[]);return errors.length;});

    if (!baseline) await check('budget-downloads','Modelos XLSX, PDF e CSV baixam sem JavaScript',async()=>{
      const ctx=await browser.newContext({baseURL,javaScriptEnabled:false,acceptDownloads:true});
      try {
        const p=await ctx.newPage();await p.goto('/guias/planilha-de-dividas/');
        const links=[['xlsx','Baixar a planilha para Excel (XLSX)'],['pdf','Baixar o modelo em PDF para imprimir'],['csv','Baixar a planilha financeira pessoal em CSV']];
        for (const [ext,name] of links) {
          const [download]=await Promise.all([p.waitForEvent('download'),p.getByRole('link',{name,exact:true}).click()]);
          const filename=`planilha-financeira-pessoal.${ext}`;
          assert.equal(download.suggestedFilename(),filename);
          const target=path.join(site,'../content',filename);
          const actual=readFileSync(await download.path());
          if(ext==='csv') {
            const template=readFileSync(target+'.template','utf8').replace(/\r?\n/g,'\r\n');
            assert.equal(actual.toString('utf8'),'\ufeff'+template);
            assert(template.trimEnd().split('\r\n').every(row=>row.split(';').length===8));
          } else {
            assert.deepEqual(actual,readFileSync(target));
            assert.equal(actual.toString('ascii',0,ext==='pdf'?5:2),ext==='pdf'?'%PDF-':'PK');
          }
        }
        return 'três downloads com nomes e conteúdo conferidos';
      } finally {await ctx.close();}
    });

    const auditCtx=await browser.newContext({baseURL,bypassCSP:true,reducedMotion:'reduce',viewport:{width:390,height:844}});
    const scan=await auditCtx.newPage();
    async function scanAxe(id,route,open){
      await check(id,`axe-core: ${route}`,async()=>{
        await state(scan,route); if(open) await open(scan);
        await scan.addScriptTag({path:axePath});
        const findings=await scan.evaluate(async()=>{const result=await axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return result.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target.join(' ')).slice(0,10)}));});
        assert.equal(findings.length,0,JSON.stringify(findings));return [];
      });
    }
    for(const route of ['/#inicio',...htmlPages.slice(1),'/__404_design__']) await scanAxe('axe:'+route,route);
    await scanAxe('axe:dialog','/#inicio',async p=>{await p.locator('#menuButton').click();await p.locator('[data-open-quiz]').first().click();});
    await scanAxe('axe:workbook','/#ferramentas');
    await auditCtx.close();await context.close();
  } finally {await browser.close();await new Promise(r=>preview.close(r));}
  const result={mode:baseline?'baseline':'candidate',engine:'Chrome/Playwright',checks:testResults,passed:testResults.filter(x=>x.status==='pass').length,total:testResults.length};
  if(reportPath) writeFileSync(reportPath,JSON.stringify(result,null,2)+'\n');
  for(const row of testResults) console.log(`${row.status.toUpperCase()} ${row.id} ${JSON.stringify(row.observed)}`);
  if(!baseline&&result.passed!==result.total) process.exitCode=1;
}
main().catch(error=>{console.error(error);process.exitCode=1;});
