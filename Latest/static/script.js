const runBtn = document.getElementById('runBtn');
const periodsEl = document.getElementById('periods');
const rmseEl = document.getElementById('rmse');
const sizesEl = document.getElementById('sizes');
const errEl = document.getElementById('error');
const ctx = document.getElementById('chart').getContext('2d');
let chart = null;
let revealInterval = null;

async function getForecast(periods=12){
  errEl.textContent = '';
  rmseEl.textContent = 'RMSE: —';
  sizesEl.textContent = 'Observations: —';
  runBtn.disabled = true;
  document.getElementById('spinner').style.display = 'inline';
  try{
    const res = await fetch(`/forecast?periods=${periods}`);
    const data = await res.json();
    console.log('forecast response', data);
    if(!res.ok || data.status === 'error'){
      errEl.textContent = data.message || 'Error fetching forecast';
      throw new Error(data.message || 'Error fetching forecast');
      return;
    }

    sizesEl.textContent = `Observations: ${data.n_obs} (train ${data.train_size} / test ${data.test_size})`;
    rmseEl.textContent = `RMSE: ${data.rmse !== null ? data.rmse.toFixed(3) : 'N/A'}`;

    // combine labels (history + forecast)
    const labels = data.history.map(d => d.ds).concat(data.forecast.map(d => d.ds));
    // actual values only for history
    const actuals = data.history.map(d => d.y).concat(new Array(data.forecast.length).fill(null));

    // prediction values: history predictions (where available) then future predictions
    const histPred = data.history.map(d => (d.yhat !== null ? d.yhat : null));
    const futurePred = data.forecast.map(d => d.yhat);
    const preds = histPred.concat(futurePred);

    // create datasets: prediction (will be revealed progressively) and actual
    const predDataset = {
      label: 'Prediction',
      data: new Array(labels.length).fill(null),
      borderColor: '#2b6cb0',
      backgroundColor: 'rgba(43,108,176,0.08)',
      tension: 0.2,
      pointRadius: 2,
      borderWidth: 2,
    };

    const actualDataset = {
      label: 'Actual',
      data: actuals,
      borderColor: '#0f172a',
      backgroundColor: '#0f172a',
      tension: 0.2,
      pointRadius: 3,
    };

    if (chart) chart.destroy();
    chart = new Chart(ctx, {
      type: 'line',
      data: { labels, datasets: [predDataset, actualDataset] },
      options: {
        responsive: true,
        scales: { x: { display: true }, y: { beginAtZero: false } },
        interaction: { mode: 'index', intersect: false }
      }
    });

    // populate sidebar summary and table
    populateSidebar(data);

    // prepare full predictions array aligned to labels (history preds + future preds)
    const fullPreds = preds; // histPred.concat(futurePred)

    // reveal prediction values progressively — start at last historical index so the trend moves forward
    if (revealInterval) { clearInterval(revealInterval); revealInterval = null; }
    const historyLen = data.history ? data.history.length : 0;
    const startIndex = Math.max(0, historyLen - 1);
    let idx = startIndex;
    const speed = 200; // fixed reveal speed (ms)

    // store full preds on chart for external controls
    chart.__fullPreds = fullPreds;

    revealInterval = setInterval(()=>{
      if(idx >= labels.length){ clearInterval(revealInterval); revealInterval = null; return; }
      const val = (fullPreds && fullPreds[idx] !== null) ? fullPreds[idx] : null;
      chart.data.datasets[0].data[idx] = val;
      chart.update('none');
      idx += 1;
    }, speed);

    // update table initially with forecast values
    fillForecastTable(data.forecast);

  }catch(e){
    console.error(e);
    errEl.textContent = e.message || 'Unknown error';
  }finally{
    runBtn.disabled = false;
    document.getElementById('spinner').style.display = 'none';
  }
}

runBtn.addEventListener('click', ()=>{
  const p = parseInt(periodsEl.value) || 12;
  getForecast(p);
});

// initial load
getForecast(parseInt(periodsEl.value || 12));

// sidebar helpers
function populateSidebar(data){
  const forecast = data.forecast || [];
  if(!forecast.length){
    document.getElementById('nextValue').textContent = '—';
    document.getElementById('avgValue').textContent = '—';
    document.getElementById('peakValue').textContent = '—';
    document.getElementById('changeValue').textContent = '—';
    return;
  }
  const next = forecast[0].yhat;
  const avg = (forecast.reduce((s,f)=>s+f.yhat,0)/forecast.length);
  const peak = Math.max(...forecast.map(f=>f.yhat));
  const lastActual = (data.history && data.history.length) ? data.history[data.history.length-1].y : null;
  const pct = lastActual ? ((next - lastActual)/lastActual)*100 : null;
  document.getElementById('nextValue').textContent = next.toFixed(1);
  document.getElementById('avgValue').textContent = avg.toFixed(1);
  document.getElementById('peakValue').textContent = peak.toFixed(1);
  document.getElementById('changeValue').textContent = pct !== null ? pct.toFixed(1) + '%' : '—';
}

function fillForecastTable(forecast){
  const tbody = document.querySelector('#forecastTable tbody');
  tbody.innerHTML = '';
  forecast.forEach(row=>{
    const tr = document.createElement('tr');
    const td1 = document.createElement('td'); td1.textContent = row.ds;
    const td2 = document.createElement('td'); td2.textContent = row.yhat.toFixed(1);
    tr.appendChild(td1); tr.appendChild(td2);
    tbody.appendChild(tr);
  });
}

// NOTE: Play/pause and speed controls were removed; reveal starts automatically at fixed speed.
