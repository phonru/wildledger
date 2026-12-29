'use strict';
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {browserTest} = require('../tools/browser.cjs');
const base = path.resolve(__dirname,'..');
const pyz = path.resolve(process.argv[2] || path.join(base,'releases','wildledger-1.0.0.pyz'));
const temp = path.join(base,'.studio','wildledger-qa');
fs.mkdirSync(temp,{recursive:true});
const file = name => path.join(temp,name);

function run(args,format,rc = 1) {
  const result = spawnSync('python',['-I','-B','-X','utf8',pyz,...args,'--format',format],
    {cwd:temp,encoding:'utf8',maxBuffer:12*1024*1024,timeout:20000});
  assert.equal(result.status,rc,String(result.error || result.stderr));
  return result.stdout;
}
const demo = JSON.parse(run(['--demo'],'json'));
fs.writeFileSync(file('demo.html'),run(['--demo'],'html'));
function make(n,count,offset) {
  const records = Array.from({length:count},(_,i) =>
    '<dataset_item><number>'+(i+1)+'</number><value>'+(i+offset)+'</value></dataset_item>').join('\n');
  return '<question type="calculatedsimple">\n<name><text>practice-'+n+'</text></name>\n'+
    '<questiontext><text><![CDATA[private-stem-</script><img src="https://invalid.test/d">]]></text></questiontext>\n'+
    '<idnumber>sample-'+n+'</idnumber><dataset_definitions><dataset_definition>\n'+
    '<name><text>x-variable-secret</text></name><status><text>private</text></status>'+
    '<type>calculatedsimple</type><distribution><text>uniform</text></distribution>\n'+
    '<minimum><text>0</text></minimum><maximum><text>99</text></maximum><decimals><text>0</text></decimals>\n'+
    '<itemcount>'+count+'</itemcount><dataset_items>\n'+records+'\n</dataset_items>'+
    '<number_of_items>'+count+'</number_of_items></dataset_definition></dataset_definitions></question>';
}
for (let k=0;k<2;k++) {
  const contents = Array.from({length:2000},(_,i)=>make(i,30,k)).join('\n');
  fs.writeFileSync(file(k?'quiz.xml':'bank.xml'),'<quiz>\n'+contents+'\n</quiz>');
}
const big = run(['bank.xml','quiz.xml'],'html');
for (const privateText of ['private-stem-','x-variable-secret','sample-1999','invalid.test','bank.xml'])
  assert.ok(!big.includes(privateText),privateText);
fs.writeFileSync(file('large.html'),big);
fs.writeFileSync(file('empty.xml'),'<quiz><question type="essay"/></quiz>');
fs.writeFileSync(file('empty.html'),run(['bank.xml','empty.xml'],'html'));
browserTest(file('demo.html'),async page=>{
  const q = selector=>page.locator(selector);
  const fits = async () => {
    const sizes=await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);
    assert.ok(sizes[0]<=sizes[1]+1,JSON.stringify(sizes));
  };
  const goto = name=>page.goto(pathToFileURL(file(name)).href);
  await q('.rowButton').first().waitFor();
  assert.equal(await q('.rowButton').count(),8);
  assert.match(await q('#detail h2').innerText(),/#003/);
  assert.equal(await q('table').count(),2);
  assert.deepEqual(await q('table').last().locator('tbody tr td:last-child').allTextContents(),['文字变化','仅题库有']);
  await fits();
  await page.screenshot({path:file('desktop.png'),fullPage:true});
  await q('#definition').selectOption('1');
  assert.match(await q('#detail').innerText(),/六项设置/);
  await q('#definition').selectOption('0');
  await q('#help').focus();
  await page.keyboard.press('Enter');
  assert.ok(await q('#guide').isVisible());
  await page.keyboard.press('Escape');
  assert.ok(await q('#guide').isHidden());
  await q('[data-filter="unpaired"]').click();
  assert.equal(await q('.rowButton').count(),1);
  assert.match(await q('#detail').innerText(),/未找到同类候选/);
  await q('[data-filter="review"]').click();
  assert.match(await q('#detail').innerText(),/参照题没有保存行/);
  await q('.rowButton').last().focus();
  await page.keyboard.press('Space');
  assert.match(await q('#detail').innerText(),/编号重复/);
  await q('#search').fill('200');
  assert.equal(await q('.rowButton').count(),0);
  assert.ok(await q('#print').isDisabled());
  await q('[data-filter="all"]').click();
  assert.match(await q('#detail').innerText(),/未见这个同名定义/);
  await q('#search').fill('003');
  assert.equal(await q('.rowButton').count(),1);
  const [download] = await Promise.all([page.waitForEvent('download'),q('#json').click()]);
  await download.saveAs(file('roundtrip.json'));
  assert.deepEqual(JSON.parse(fs.readFileSync(file('roundtrip.json'),'utf8')),demo);
  await page.emulateMedia({media:'print'});
  assert.ok(await q('aside').isHidden());
  assert.ok(await q('#detail').isVisible());
  await page.pdf({path:file('current.pdf'),format:'A4',preferCSSPageSize:true});
  await page.emulateMedia({media:'screen'});
  await q('#search').fill('');
  for (const width of [320,390,730,731,900,1024]) {
    await page.setViewportSize({width,height:856});
    await q('.rowButton').nth(1).click();
    await fits();
    if (width===390) {
      assert.ok(await q('#detail').evaluate(node=>document.activeElement===node));
      await page.evaluate(()=>window.scrollTo(0,0));
      await page.screenshot({path:file('mobile.png'),fullPage:true});
    }
  }
  await goto('empty.html');
  assert.match(await q('#detail').innerText(),/无法核对/);
  assert.ok(await q('#print').isDisabled());
  await goto('large.html');
  assert.equal(await q('#aCount').textContent(),'2000');
  assert.equal(await q('#bCount').textContent(),'2000');
  assert.equal(await q('.rowButton').count(),8);
  await q('#next').click();
  assert.match(await q('#detail h2').innerText(),/#009/);
  await q('#prev').click();
  await q('#search').fill('2000');
  assert.match(await q('#detail h2').innerText(),/#2000/);
  assert.equal(await q('table').last().locator('tbody tr').count(),12);
  await q('#later').click();
  await q('#later').click();
  assert.equal(await q('table').last().locator('tbody tr').count(),6);
  assert.equal(await q('table').last().locator('tbody tr').last().locator('td').first().innerText(),'30');
  assert.ok(await q('#later').isDisabled());
  await q('#earlier').click();
  await page.setViewportSize({width:320,height:740});
  await fits();
  console.log('Verified local report, 8 demo items, JSON equality, keyboard, print layout, 6 widths, 2000 x 30 rows per XML, empty case and pagination.');
},{width:1360,height:960}).catch(err=>{console.error(err);process.exitCode=1;});
