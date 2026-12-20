'use strict';
var $ = function (s) { return document.querySelector(s); };
var $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };

var analysisRows = [];

function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function fmt(n) { return Number(n).toLocaleString('ru-RU'); }
function showMsg(el, html, ok) {
  el.innerHTML = html;
  el.className = 'msg show ' + (ok ? 'ok' : 'err');
}
function hideMsg(el) { el.className = 'msg'; el.innerHTML = ''; }

function switchTab(id) {
  $$('.menu-item').forEach(function (b) { b.classList.toggle('active', b.dataset.tab === id); });
  $$('.tab-section').forEach(function (s) { s.hidden = (s.id !== 'tab-' + id); });
}

function updatePeriodInfo() {
  var sel = $('#quarter');
  var opt = sel.options[sel.selectedIndex];
  var info = $('#periodInfo');
  if (info) info.textContent = opt ? ('Выбран период: ' + opt.textContent) : '';
}

/* ---------- Анализ закупки ---------- */

function putColumnsIntoTextareas(stub) {
  $('#colNamesMs').value = stub.names_ms || '';
  $('#colNamesIp').value = stub.names_ip || '';
  $('#colRms').value = stub.r_ms || '';
  $('#colRip').value = stub.r_ip || '';
  $('#colSms').value = stub.s_ms || '';
  $('#colSip').value = stub.s_ip || '';
}

function putRowsIntoTextareas(rows) {
  $('#colNamesMs').value = rows.map(function (r) { return r.name; }).join('\n');
  $('#colNamesIp').value = rows.map(function (r) { return r.name_ip || r.name; }).join('\n');
  $('#colRms').value  = rows.map(function (r) { return r.rMS; }).join('\n');
  $('#colRip').value  = rows.map(function (r) { return r.rIP; }).join('\n');
  $('#colSms').value  = rows.map(function (r) { return r.sMS; }).join('\n');
  $('#colSip').value  = rows.map(function (r) { return r.sIP; }).join('\n');
}

async function fillStub() {
  updatePeriodInfo();
  var pid = $('#quarter').value;
  var saved = await window.pywebview.api.get_saved_analysis(pid);
  if (saved && saved.rows && saved.rows.length) {
    putRowsIntoTextareas(saved.rows);
  } else {
    var stub = await window.pywebview.api.get_period_stub(pid);
    putColumnsIntoTextareas(stub);
  }
  hideMsg($('#analysisMsg'));
}

async function formAnalysis() {
  var msg = $('#analysisMsg');
  var pid = $('#quarter').value;
  var res = await window.pywebview.api.parse_and_analyze_cols(
    $('#colNamesMs').value,
    $('#colNamesIp').value,
    $('#colRms').value,
    $('#colRip').value,
    $('#colSms').value,
    $('#colSip').value,
    pid
  );
  if (!res.ok) {
    showMsg(msg, esc(res.error || 'Ошибка разбора.'), false);
    return;
  }
  analysisRows = res.rows.map(function (r) {
    return {
      name: r.name, name_ip: r.name_ip || r.name,
      rMS: r.rMS, rIP: r.rIP, sMS: r.sMS, sIP: r.sIP,
      ordered: r.ordered || '', status: r.status
    };
  });
  renderAnalysis();
  showMsg(msg, 'Данные загружены: ' + res.rows.length + ' номенклатур. ' +
    (res.error ? esc(res.error) : 'Заполните при необходимости «Заказано по факту».'),
    !res.error);
}

function renderAnalysis() {
  $('#analysisResult').hidden = false;
  $('#orderCard').hidden = false;
  var tbody = $('#analysisBody');
  tbody.innerHTML = '';
  analysisRows.forEach(function (r, i) {
    var st = r.status;
    var tr = document.createElement('tr');
    tr.className = st.cls;
    tr.innerHTML =
      '<td>' + esc(r.name) + '</td>' +
      '<td>' + esc(r.name_ip || r.name) + '</td>' +
      '<td class="num">' + fmt(r.rMS) + '</td>' +
      '<td class="num">' + fmt(r.rIP) + '</td>' +
      '<td class="num">' + fmt(r.sMS) + '</td>' +
      '<td class="num">' + fmt(r.sIP) + '</td>' +
      '<td class="num"><input type="text" class="ordered-input" data-i="' + i + '" value="' + esc(r.ordered) + '"></td>' +
      '<td class="st st-' + st.cls + '" title="' + esc(st.label) + '">' + esc(st.label) + '</td>';
    tbody.appendChild(tr);
  });
  renderOrderList();
}

function renderOrderList() {
  var list = analysisRows.filter(function (r) { return r.status.cls !== 'green'; });
  var wrap = $('#orderList');
  if (!list.length) {
    wrap.innerHTML = '<p class="hint" style="margin:0">Заказывать не требуется — все позиции в зелёной зоне.</p>';
    return;
  }
  var html = '<div class="table-wrap"><table><thead><tr><th style="width:50%">Номенклатура МС</th><th style="width:25%">Статус</th><th class="num" style="width:25%">Рекомендуемое кол-во, шт</th></tr></thead><tbody>';
  var total = 0;
  list.forEach(function (r) {
    var st = r.status;
    total += st.qty;
    html += '<tr class="' + st.cls + '"><td>' + esc(r.name) + '</td><td class="st st-' + st.cls + '">' + esc(st.label) + '</td><td class="num">' + fmt(st.qty) + '</td></tr>';
  });
  html += '</tbody></table></div><p style="margin:10px 0 0"><b>Итого к заказу: ' + fmt(total) + ' шт.</b></p>';
  wrap.innerHTML = html;
}

/* ---------- Потребность контрагентов ---------- */

function updateRowButtons(block) {
  var rows = block.querySelectorAll('.order-row');
  var show = rows.length > 1;
  rows.forEach(function (r) { r.querySelector('.del-order').style.display = show ? '' : 'none'; });
}

function addCounterBlock(data) {
  var wrap = $('#counterBlocks');
  var div = document.createElement('div');
  div.className = 'counter-block';
  div.innerHTML =
    '<div class="cb-head"><label style="margin-top:0">Контрагент</label>' +
    '<button type="button" class="small-btn del-counter">Удалить контрагента</button></div>' +
    '<input type="text" class="cname" placeholder="Название контрагента">' +
    '<label>Заказы (вставьте таблицу из 1С)</label>' +
    '<textarea class="orders-text" placeholder="Заказ № ... | Общее кол-во 50&#10;номенклатура 30&#10;номенклатура 20"></textarea>' +
    '<label>Потребность (кол-во), шт — общая за период</label>' +
    '<input type="text" class="cneed" style="max-width:260px" placeholder="Например, 1500">';
  if (data) {
    div.querySelector('.cname').value = data.name || '';
    div.querySelector('.orders-text').value = data.orders_text || '';
    div.querySelector('.cneed').value = (data.need !== undefined && data.need !== null) ? data.need : '';
  }
  div.querySelector('.del-counter').addEventListener('click', function () {
    div.remove();
    if (!$('#counterBlocks').children.length) addCounterBlock();
  });
  wrap.appendChild(div);
}

function collectCounterBlocks() {
  return $$('#counterBlocks .counter-block').map(function (b) {
    return {
      name: b.querySelector('.cname').value.trim(),
      orders_text: b.querySelector('.orders-text').value,
      need: b.querySelector('.cneed').value,
    };
  });
}

async function calcCounter() {
  var msg = $('#counterMsg');
  var blocks = collectCounterBlocks();
  var pid = $('#quarter').value;
  await window.pywebview.api.save_counterparties(blocks);

  var res = await window.pywebview.api.calc_counter(blocks, pid);
  if (res.errors && res.errors.length) {
    showMsg(msg, res.errors.map(esc).join('<br>'), false);
    return;
  }
  var html = '<div class="table-wrap"><table><thead><tr><th>Номенклатура</th><th class="num">Факт остаток, шт</th><th class="num">Потребность контрагентов, шт</th><th class="num">Рекомендуется к заказу, шт</th></tr></thead><tbody>';
  res.items.forEach(function (v) {
    html += '<tr><td>' + esc(v.name) + '</td>' +
            '<td class="num">' + (v.has_stock ? fmt(v.stock) : 'нет в анализе (0)') + '</td>' +
            '<td class="num">' + fmt(v.need) + '</td>' +
            '<td class="num">' + fmt(v.rec) + '</td></tr>';
  });
  html += '</tbody></table></div><p class="hint" style="margin:10px 0 0">Рекомендуемое кол-во = max(0; Потребность контрагентов − Факт остаток).</p>';
  if (res.warnings && res.warnings.length) showMsg(msg, res.warnings.map(esc).join('<br>'), false); else hideMsg(msg);
  $('#counterResultCard').hidden = false;
  $('#counterResult').innerHTML = html;
}

async function resetAll() {
  if (!window.confirm('Удалить всю базу данных приложения (magnet_app_data.json)?')) return;
  await window.pywebview.api.reset_all();
  analysisRows = [];
  $('#analysisResult').hidden = true;
  $('#orderCard').hidden = true;
  $('#counterResultCard').hidden = true;
  $('#counterBlocks').innerHTML = '';
  addCounterBlock();
  await fillStub();
  showMsg($('#counterMsg'), 'База сброшена.', true);
}

/* ---------- Инициализация ---------- */

window.addEventListener('pywebviewready', async function () {
  var qsel = $('#quarter');
  var periods = await window.pywebview.api.get_periods();
  periods.forEach(function (p) {
    var o = document.createElement('option');
    o.value = p.id;
    o.textContent = p.label;
    qsel.appendChild(o);
  });
  qsel.value = await window.pywebview.api.get_last_period();
  if (!qsel.value) qsel.selectedIndex = 0;
  updatePeriodInfo();
  await fillStub();

  var saved = await window.pywebview.api.get_counterparties();
  if (saved && saved.length) saved.forEach(function (b) { addCounterBlock(b); });
  else addCounterBlock();

  qsel.addEventListener('change', fillStub);
  $('#btnParse').addEventListener('click', formAnalysis);
  $('#addCounter').addEventListener('click', function () { addCounterBlock(); });
  $('#btnAddAll').addEventListener('click', async function () {
    var blocks = collectCounterBlocks();
    await window.pywebview.api.save_counterparties(blocks);
    showMsg($('#counterMsg'), 'Сохранено контрагентов: ' + blocks.length + '.', true);
  });
  $('#btnCalc').addEventListener('click', calcCounter);
  $('#btnReset').addEventListener('click', resetAll);
  $$('.menu-item').forEach(function (b) { b.addEventListener('click', function () { switchTab(b.dataset.tab); }); });

  $('#analysisBody').addEventListener('input', async function (e) {
    var inp = e.target.closest ? e.target.closest('.ordered-input') : null;
    if (!inp) return;
    var idx = +inp.dataset.i;
    var val = inp.value;
    analysisRows[idx].ordered = val;

    var row = analysisRows[idx];
    var st = await window.pywebview.api.recalculate_status(
      row.sMS + row.sIP, row.rMS + row.rIP, val
    );
    analysisRows[idx].status = st;

    var tr = inp.closest('tr');
    if (tr) {
      tr.className = st.cls;
      var lastCell = tr.querySelector('td:last-child');
      if (lastCell) {
        lastCell.className = 'st st-' + st.cls;
        lastCell.textContent = st.label;
        lastCell.title = st.label;
      }
    }
    renderOrderList();
    await window.pywebview.api.save_ordered(qsel.value, idx, val);
  });
});