/* Homepage: independent price and daily benchmark observation timestamps. */
(function () {
  'use strict';
  var index = window.VPSFinderIndex;
  var datePattern = /^\d{4}-\d{2}-\d{2}$/;
  if (index && Array.isArray(index.products)) {
    document.querySelectorAll('[data-home-price]').forEach(function(card) {
      var plan = index.products.find(function(p) { return p.id === card.dataset.homePrice; });
      var date = card.querySelector('[data-price-date]');
      if (plan && date && datePattern.test(plan.priceObservedAt || '')) {
        date.textContent = 'Checked ' + plan.priceObservedAt;
      }
    });
  }
  var profiles = ['hostinger-kvm-1', 'vultr-high-performance-4gb', 'digitalocean-basic-4gb'];
  var metrics = ['cpu_single_eps', 'cpu_all_eps', 'download_mbps'];
  var number = new Intl.NumberFormat('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  profiles.forEach(function(profile) {
    fetch('/data/benchmarks/' + profile + '/history.json', {cache: 'no-cache'})
      .then(function(response) { if (!response.ok) throw Error('History unavailable'); return response.json(); })
      .then(function(data) {
        if (!Array.isArray(data.runs)) return;
        var daily = data.runs.filter(function(run) {
          return run.scope === 'daily' && typeof run.finished_utc === 'string' &&
            Number.isFinite(Date.parse(run.finished_utc)) &&
            metrics.every(function(k) { return Number.isFinite(run.metrics && run.metrics[k] && run.metrics[k].median); });
        }).sort(function(a,b) { return b.finished_utc.localeCompare(a.finished_utc); })[0];
        var disk = data.runs.filter(function(run) {
          return ['disk','full'].includes(run.scope) && typeof run.finished_utc === 'string' && Number.isFinite(Date.parse(run.finished_utc)) && Number.isFinite(run.metrics && run.metrics.disk_4k_read_iops && run.metrics.disk_4k_read_iops.median);
        }).sort(function(a,b) { return b.finished_utc.localeCompare(a.finished_utc); })[0];
        var day = daily ? daily.finished_utc.slice(0,10) : '';
        document.querySelectorAll('[data-home-benchmark="' + profile + '"]').forEach(function(card) {
          var date = card.querySelector('[data-daily-date]');
          if (daily && (!date || day >= date.textContent.slice(0,10))) {
          card.querySelectorAll('[data-daily-metric]').forEach(function(el) {
            var metric = daily.metrics[el.dataset.dailyMetric];
            if (metric && Number.isFinite(metric.median)) el.textContent = number.format(metric.median);
          });
          card.querySelectorAll('[data-daily-date]').forEach(function(el) { el.textContent = day + ' UTC'; });
          }
          var diskDate = card.querySelector('[data-disk-date]');
          if (disk && diskDate && disk.finished_utc.slice(0,10) >= diskDate.textContent.slice(0,10)) {
            card.querySelectorAll('[data-disk-metric]').forEach(function(el) { el.textContent = Math.round(disk.metrics.disk_4k_read_iops.median).toLocaleString('en-US'); });
            diskDate.textContent = disk.finished_utc.slice(0,10) + ' UTC';
          }
        });
      }).catch(function() { /* Preserve the last verified static fallback. */ });
  });
}());
