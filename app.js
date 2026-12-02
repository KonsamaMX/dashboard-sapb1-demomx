(function () {
  'use strict';

  const SUBTITLES = {
    resumen: 'Resumen | ¿Qué pedidos están pendientes por surtir y qué artículos están sin stock?',
    inventario: 'Inventario | ¿Dónde está concentrado el stock y qué artículos están sin stock?',
    'que-pedir': 'Qué pedir | ¿Qué artículos hay que surtir primero por monto pendiente?',
  };

  let resumenData = null;
  let inventarioData = null;
  let quePedirData = null;
  let metaData = null;

  const charts = {};

  const fmtMoney = new Intl.NumberFormat('es-MX', {
    style: 'currency',
    currency: 'MXN',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  const fmtNumber = new Intl.NumberFormat('es-MX', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });

  function formatCompactMoney(value) {
    if (value >= 1_000_000) {
      return '$' + (value / 1_000_000).toFixed(2) + ' mill.';
    }
    return fmtMoney.format(value);
  }

  function formatDate(isoString) {
    if (!isoString || isoString === '—') return 'desconocida';
    const date = new Date(isoString);
    if (isNaN(date.getTime())) return isoString;
    const options = {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    };
    return date.toLocaleDateString('es-MX', options).replace(',', '') + ' hrs';
  }

  function showError(lastDate) {
    const overlay = document.getElementById('error-overlay');
    const dateSpan = document.getElementById('error-date');
    dateSpan.textContent = formatDate(lastDate);
    overlay.classList.remove('hidden');
  }

  function updateFooter() {
    const dateText = metaData && metaData.generated_at ? formatDate(metaData.generated_at) : '—';
    document.getElementById('last-update').textContent = 'Última actualización: ' + dateText;
  }

  function updateKPIs() {
    if (!resumenData) return;
    document.getElementById('kpi-monto').textContent = formatCompactMoney(resumenData.monto_pendiente);
    document.getElementById('kpi-pct').textContent = resumenData.pct_sin_stock.toFixed(2) + '%';
    document.getElementById('kpi-pedidos').textContent = fmtNumber.format(resumenData.pedidos_abiertos);
  }

  function renderVentasChart() {
    const el = document.getElementById('chart-ventas');
    if (!el || !resumenData) return;
    const data = resumenData.ventas_por_anio;
    const chart = echarts.init(el);
    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: function (params) {
          const p = params[0];
          return p.name + ': ' + fmtMoney.format(p.value);
        },
      },
      grid: { left: '3%', right: '18%', bottom: '3%', top: '10%', containLabel: true },
      xAxis: {
        type: 'category',
        data: data.map(d => String(d.anio)),
        name: 'Año',
        axisLine: { lineStyle: { color: '#999' } },
      },
      yAxis: {
        type: 'value',
        name: 'Ventas totales',
        axisLabel: {
          formatter: function (value) {
            return '$' + (value / 1_000_000).toFixed(0) + ' mill.';
          },
        },
        splitLine: { lineStyle: { type: 'dashed', color: '#eee' } },
      },
      series: [{
        data: data.map(d => d.ventas),
        type: 'bar',
        itemStyle: { color: '#1E7AF7' },
        barMaxWidth: 40,
        label: {
          show: true,
          position: 'top',
          formatter: function (p) {
            return '$' + (p.value / 1_000_000).toFixed(0) + ' mill.';
          },
        },
      }],
    });
    charts.ventas = chart;
  }

  function renderTop5Chart() {
    const el = document.getElementById('chart-top5');
    if (!el || !resumenData) return;
    const data = resumenData.top_5.slice().reverse();
    const chart = echarts.init(el);
    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: function (params) {
          const p = params[0];
          return p.name + ': ' + fmtMoney.format(p.value);
        },
      },
      grid: { left: '3%', right: '8%', bottom: '3%', top: '3%', containLabel: true },
      xAxis: {
        type: 'value',
        axisLabel: {
          formatter: function (value) {
            return '$' + (value / 1_000_000).toFixed(0) + ' mill.';
          },
        },
        splitLine: { lineStyle: { type: 'dashed', color: '#eee' } },
      },
      yAxis: {
        type: 'category',
        data: data.map(d => d.item_name),
        name: 'ItemName',
        axisLine: { lineStyle: { color: '#999' } },
      },
      series: [{
        data: data.map(d => d.monto_pendiente),
        type: 'bar',
        itemStyle: { color: '#1E7AF7' },
        label: {
          show: true,
          position: 'right',
          formatter: function (p) {
            return '$' + (p.value / 1_000_000).toFixed(2) + ' mill.';
          },
        },
        barMaxWidth: 28,
      }],
    });
    charts.top5 = chart;
  }

  function renderAlmacenChart() {
    const el = document.getElementById('chart-almacen');
    if (!el || !inventarioData) return;
    const data = inventarioData.pct_sin_stock_por_almacen;
    const chart = echarts.init(el);
    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: function (params) {
          const p = params[0];
          return 'Almacén ' + p.name + ': ' + p.value.toFixed(2) + '%';
        },
      },
      grid: { left: '3%', right: '8%', bottom: '3%', top: '10%', containLabel: true },
      xAxis: {
        type: 'category',
        data: data.map(d => d.whs_code),
        name: 'WhsCode',
        axisLine: { lineStyle: { color: '#999' } },
      },
      yAxis: {
        type: 'value',
        name: '% sin stock por almacén',
        max: 100,
        axisLabel: { formatter: '{value}%' },
        splitLine: { lineStyle: { type: 'dashed', color: '#eee' } },
      },
      series: [{
        data: data.map(d => d.pct_sin_stock),
        type: 'bar',
        itemStyle: { color: '#1E7AF7' },
        barMaxWidth: 50,
        label: {
          show: true,
          position: 'top',
          formatter: function (p) {
            return p.value.toFixed(2) + '%';
          },
        },
      }],
    });
    charts.almacen = chart;
  }

  function renderSinStockTable(rows) {
    const tbody = document.querySelector('#tabla-sin-stock tbody');
    tbody.innerHTML = '';
    if (!rows) return;
    rows.forEach(r => {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${r.item_code}</td>
        <td>${r.item_name}</td>
        <td>${r.whs_code}</td>
        <td>${r.on_hand.toFixed(2)}</td>
      `;
      tbody.appendChild(tr);
    });
  }

  function filterSinStock() {
    if (!inventarioData) return;
    const q = document.getElementById('buscar-sin-stock').value.toLowerCase();
    const rows = inventarioData.articulos_sin_stock.filter(r =>
      r.item_code.toLowerCase().includes(q) ||
      r.item_name.toLowerCase().includes(q) ||
      r.whs_code.toLowerCase().includes(q)
    );
    renderSinStockTable(rows);
  }

  let quePedirSort = { column: 'monto_pendiente', dir: 'desc' };

  function renderQuePedirTable() {
    if (!quePedirData) return;
    const tbody = document.querySelector('#tabla-que-pedir tbody');
    tbody.innerHTML = '';

    const rows = quePedirData.items.slice().sort((a, b) => {
      const col = quePedirSort.column;
      let av = a[col];
      let bv = b[col];
      if (typeof av === 'string') {
        av = av.toLowerCase();
        bv = bv.toLowerCase();
      }
      if (av < bv) return quePedirSort.dir === 'asc' ? -1 : 1;
      if (av > bv) return quePedirSort.dir === 'asc' ? 1 : -1;
      return 0;
    });

    rows.forEach(r => {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${r.item_code}</td>
        <td>${r.item_name}</td>
        <td class="num">${r.unidades_pendientes.toLocaleString('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
        <td class="num">${fmtMoney.format(r.monto_pendiente)}</td>
      `;
      tbody.appendChild(tr);
    });

    document.getElementById('total-cantidad').textContent =
      quePedirData.total_unidades_pendientes.toLocaleString('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    document.getElementById('total-monto').textContent = fmtMoney.format(quePedirData.total_monto_pendiente);
  }

  function initSort() {
    const headers = document.querySelectorAll('#tabla-que-pedir th[data-sort]');
    headers.forEach(th => {
      th.addEventListener('click', () => {
        const col = th.dataset.sort;
        if (quePedirSort.column === col) {
          quePedirSort.dir = quePedirSort.dir === 'asc' ? 'desc' : 'asc';
        } else {
          quePedirSort.column = col;
          quePedirSort.dir = 'asc';
        }
        renderQuePedirTable();
      });
    });
  }

  function switchTab(tabId) {
    document.querySelectorAll('.tab').forEach(btn => {
      const isTarget = btn.dataset.tab === tabId;
      btn.classList.toggle('active', isTarget);
      btn.setAttribute('aria-selected', String(isTarget));
    });
    document.querySelectorAll('.tab-panel').forEach(panel => {
      panel.classList.toggle('active', panel.id === tabId);
    });
    document.getElementById('page-subtitle').textContent = SUBTITLES[tabId];

    // Re-render charts after layout is visible
    setTimeout(() => {
      Object.values(charts).forEach(chart => chart && chart.resize());
    }, 50);
  }

  function initTabs() {
    document.querySelectorAll('.tab').forEach(btn => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });
  }

  function resizeCharts() {
    Object.values(charts).forEach(chart => chart && chart.resize());
  }

  async function loadData() {
    try {
      const [res, inv, qp, meta] = await Promise.all([
        fetch('data/resumen.json'),
        fetch('data/inventario.json'),
        fetch('data/que_pedir.json'),
        fetch('data/meta.json'),
      ]);

      if (!res.ok || !inv.ok || !qp.ok || !meta.ok) {
        throw new Error('Algunos JSONs no se pudieron cargar');
      }

      resumenData = await res.json();
      inventarioData = await inv.json();
      quePedirData = await qp.json();
      metaData = await meta.json();

      updateFooter();
      updateKPIs();
      renderVentasChart();
      renderTop5Chart();
      renderAlmacenChart();
      renderSinStockTable(inventarioData.articulos_sin_stock);
      renderQuePedirTable();

      document.getElementById('buscar-sin-stock').addEventListener('input', filterSinStock);
    } catch (err) {
      console.error('Error cargando datos:', err);
      updateFooter();
      showError(metaData && metaData.generated_at ? metaData.generated_at : null);
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initSort();
    loadData();
    window.addEventListener('resize', resizeCharts);
  });
})();
