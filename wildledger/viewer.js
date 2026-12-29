'use strict';
(() => {
  const byId = id => document.getElementById(id);
  const {report, states, basis, problems, caveat} = JSON.parse(byId('payload').textContent);
  const kind = {calculated:'计算题', calculatedmulti:'计算选择题', calculatedsimple:'简单计算题'};
  const status = {...states, source_only:'仅题库有', target_only:'仅测验有'};
  const labels = {status:'共享状态', type:'定义类型', distribution:'分布', minimum:'下界',
    maximum:'上界', decimals:'小数位', itemcount:'声明行数', number_of_items:'列报行数'};
  const sides = {source:'题库', target:'测验'};
  const all = report.items;
  const perPage = 8, linePage = 12;
  let rows = all, filter = 'all', page = 0, selected = report.demo ? all[1] : all[0];
  let definition = 0, subpage = 0;
  const el = (tag, text, cls) => {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  };
  const block = (cls,...children) => {
    const group = el('div',undefined,cls);
    group.append(...children);
    return group;
  };
  const num = item => '#' + String(item.ordinal).padStart(3,'0');
  const fileLine = n => n == null ? '—' : '第 '+n+' 行';
  const tag = state => el('span',status[state],'tag '+state);
  function table(headings, label) {
    const grid = el('table');
    grid.setAttribute('aria-label', label);
    const tr = grid.createTHead().insertRow();
    for (const text of headings) {
      const th = el('th',text);
      th.scope = 'col';
      tr.append(th);
    }
    const body = grid.createTBody();
    return [grid, cells => {
      const row = body.insertRow();
      for (const text of cells) {
        const cell = row.insertCell();
        if (typeof text === 'object') cell.append(text);
        else cell.textContent = text;
      }
    }];
  }
  function viewSpot(row) {
    return block('spot',...['source','target'].map(key => {
      const loc = row[key], count = row[key+'_count'];
      const title = sides[key] + (key === 'source' ? ' · 参照' : ' · 目标');
      return block('', el('span',title), el('b',loc ? num(loc)+' · '+fileLine(loc.line) : '无唯一参照'),
        el('span',count == null ? '未比较定义' : '定义 '+count+' 个'));
    }));
  }
  function notices(key,info) {
    const messages = {empty:'没有可读的保存行', tally:'列报行数与实有不符',
      no_tally:'未列报 number_of_items', extra:'实有行数超过声明', gap:'首个缺号为 '+info.first_gap,
      beyond:'有编号超出声明范围'};
    return sides[key]+' · '+info.flags.map(f => messages[f]).join('，')+'。';
  }
  function rowTable(data,root) {
    const length = data.rows.length;
    if (!length) return;
    const [grid,add] = table(['编号','题库位置','测验位置','观察结果'],'保存行编号差异');
    const start = subpage * linePage;
    for (const [n,a,b] of data.rows.slice(start,start+linePage)) {
      const text = !a ? '仅测验有' : !b ? '仅题库有' : '文字变化';
      add([String(n),fileLine(a),fileLine(b),el('span',text,'delta')]);
    }
    root.append(el('h3','编号差异 · '+length+' 行','data-head'),grid);
    if (length <= linePage) return;
    const pages = Math.ceil(length / linePage);
    function turn(increment, title, id) {
      const button = el('button',title);
      button.id = id;
      button.disabled = subpage+increment < 0 || subpage+increment >= pages;
      button.onclick = () => {
        subpage += increment;
        show();
        const next = byId(id);
        (next.disabled ? byId(increment > 0 ? 'earlier':'later') : next).focus({preventScroll:true});
        byId('range').scrollIntoView({block:'nearest'});
        byId('notice').textContent = byId('range').textContent;
      };
      return button;
    }
    const range = el('span','明细第 '+(subpage+1)+' / '+pages+' 页');
    range.id = 'range';
    root.append(block('navigator',turn(-1,'上一页','earlier'),range,turn(1,'下一页','later')));
  }
  function dataset(d,root) {
    const [tableNode,add] = table(['文件','定义位置','声明','列报','实有'],'保存行计数');
    const flags = [];
    for (const key of ['source','target']) {
      const info = d[key];
      if (!info) add([sides[key],'未见定义','—','—','—']);
      else {
        add([sides[key],num(info)+' · '+fileLine(info.line),info.itemcount,info.number_of_items ?? '—',info.actual]);
        if (info.flags.length) flags.push(el('p',notices(key,info)));
      }
    }
    root.append(tableNode);
    if (flags.length) root.append(block('callout',...flags));
    if (d.fields.length) {
      root.append(el('p','设置或计数变化 · '+d.fields.map(f=>labels[f]).join('、'),'detail-note'));
    }
    if (d.state === 'source_only') {
      root.append(el('p','测验文件中未见这个同名定义。请在两边的题目位置核对通配符与版本。','callout different'));
    } else if (d.state === 'target_only') {
      root.append(el('p','题库文件中未见这个同名定义。请确认分类、版本与名称。','callout different'));
    } else if (d.state === 'equal') {
      root.append(el('p','这个定义的六项设置、两处计数、编号及保存值文字相同。','callout equal'));
    }
    rowTable(d,root);
    if (d.rows.length) root.append(el('p','明细只列差异。文字变化包括数值写法不同，例如 1 与 1.0。','detail-note'));
  }
  function show() {
    const root = byId('detail'), row = selected;
    root.replaceChildren();
    if (!row) {
      const message = !all.length ? '测验中没有支持的计算题，无法核对。请检查文件与导出范围。' :
        '没有符合条件的题目。可清空序号或选择“全部”。';
      root.append(el('p',message,'empty'));
      byId('print').disabled = true;
      byId('notice').textContent = message;
      return;
    }
    byId('print').disabled = false;
    const heading = '测验 '+num(row.target);
    root.append(block('card-head',block('title-group',el('h2',heading),tag(row.state)),
      el('span',kind[row.kind],'micro-note')),
      el('p',basis[row.basis],'meta'),viewSpot(row));
    if (row.state === 'unpaired') {
      root.append(el('p','没有自动比较这道题。请在原题库里确认题型、题名、题号及版本。','callout'));
    }
    if (row.baseline === false) {
      root.append(el('p','参照题没有保存行，无法据此核实原有值。请检查原题库分类导出。','callout'));
    }
    for (const p of row.problems) {
      root.append(el('p',sides[p.side]+' · '+fileLine(p.line)+' · '+p.field+' · '+problems[p.issue]+'。此题需人工复核。','callout'));
    }
    if (row.datasets.length) {
      const d = row.datasets[definition];
      const title = block('data-title',block('title-group',el('h3','通配符定义'),tag(d.state)));
      if (row.datasets.length>1) {
        const choice = el('select');
        choice.id = 'definition';
        choice.setAttribute('aria-label','切换定义');
        row.datasets.forEach((item,i) => {
          const option = el('option',(i+1)+' / '+row.datasets.length+' · '+status[item.state]);
          option.value = i;
          choice.append(option);
        });
        choice.value = definition;
        choice.onchange = () => {
          definition = Number(choice.value); subpage = 0; show(); byId('definition').focus({preventScroll:true});
        };
        title.append(choice);
      } else title.append(el('span','1 / 1','micro-note'));
      root.append(title);
      dataset(d,root);
    }
    byId('notice').textContent = heading+'，'+states[row.state] +
      (row.datasets.length ? '，当前定义 '+(definition+1)+'，共 '+row.datasets.length+' 个。':'。');
  }
  function choose(row) {
    selected = row;
    subpage = 0;
    definition = Math.max(0,row?.datasets.findIndex(d=>d.state!=='equal') ?? 0);
    show();
  }
  function renderList() {
    const list = byId('list');
    list.replaceChildren();
    const pages = Math.ceil(rows.length/perPage);
    byId('prev').disabled = !page;
    byId('next').disabled = page+1 >= pages;
    byId('result').textContent = pages ? (page+1)+' / '+pages+' 页 · '+rows.length+' 道' : '0 道';
    for (const row of rows.slice(page*perPage,(page+1)*perPage)) {
      const button = el('button',undefined,'rowButton');
      button.setAttribute('aria-current',String(row===selected));
      button.append(el('b',num(row.target)),el('span',fileLine(row.target.line),'hint'),tag(row.state));
      button.onclick = () => {
        for (const btn of list.children) btn.setAttribute('aria-current',String(button===btn));
        choose(row);
        if (window.matchMedia('(max-width:730px)').matches) {
          byId('detail').focus({preventScroll:true});
          byId('detail').scrollIntoView({block:'start'});
        }
      };
      list.append(button);
    }
  }
  function apply() {
    const value = byId('search').value.trim();
    rows = all.filter(r => (filter === 'all' || r.state === filter) &&
      (!value || (/^\d+$/.test(value) && Number(value) === r.target.ordinal)));
    page = 0;
    choose(rows[0]);renderList();
  }
  byId('aCount').textContent = report.source.calculated;
  byId('bCount').textContent = report.target.calculated;
  byId('scope').textContent = caveat;
  byId('demo').hidden = !report.demo;
  for (const [key,title] of Object.entries({all:'全部',...states})) {
    const button = el('button',undefined,'metric '+key);
    button.append(el('span',title),el('b',key === 'all' ? all.length : report.summary[key]));
    button.dataset.filter = key;
    button.setAttribute('aria-pressed',String(filter === key));
    button.onclick = () => {
      for (const btn of byId('filters').children) btn.setAttribute('aria-pressed',String(button===btn));
      filter = key;
      byId('search').value = '';
      apply();
    };
    byId('filters').append(button);
  }
  byId('search').oninput = apply;
  function turnPage(delta) {
    page += delta;
    choose(rows[page*perPage]);
    renderList();
    byId('list').firstElementChild?.focus();
  }
  byId('prev').onclick = () => turnPage(-1);
  byId('next').onclick = () => turnPage(1);
  byId('help').onclick = () => byId('guide').showModal();
  byId('close').onclick = () => byId('guide').close();
  byId('print').onclick = () => window.print();
  byId('json').onclick = () => {
    const link = el('a');
    link.href = URL.createObjectURL(new Blob([JSON.stringify(report)+'\n'],{type:'application/json'}));
    link.download = report.demo ? 'wildledger-demo.json' : 'wildledger.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  };
  choose(selected);
  renderList();
})();
