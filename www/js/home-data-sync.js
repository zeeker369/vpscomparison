/* Homepage: one dated benchmark selection per metric, shared by cards, table and charts. */
(function () {
  'use strict';
  var index=window.VPSFinderIndex;
  var datePattern=/^\d{4}-\d{2}-\d{2}$/;
  var profiles=['hostinger-kvm-1','vultr-high-performance-4gb','digitalocean-basic-4gb'];
  var priceIds=['hostinger-kvm-1','vultr-hp-4gb','digitalocean-basic-4gb'];
  var dailyKeys=['cpu_single_eps','cpu_all_eps','memory_read_mib_s','memory_write_mib_s','download_mbps','upload_mbps','cpu_steal_pct'];
  var pingKeys=['ping_cloudflare_ms','ping_google_ms','ping_cloudflare_loss_pct','ping_google_loss_pct'];
  var diskKeys=['disk_4k_read_iops','disk_4k_write_iops','disk_1m_read_mib_s','disk_1m_write_mib_s','disk_1m_write_wall_mib_s','disk_4k_read_mib_s','disk_4k_write_mib_s'];
  var keys=dailyKeys.concat(pingKeys,diskKeys);
  function plan(id){return index&&Array.isArray(index.products)?index.products.find(function(p){return p.id===id;}):null;}
  function format(k,v){
    var precision=/iops$|^memory_/.test(k)?0:(/ping_.*_ms$|cpu_steal_pct/.test(k)?3:2);
    return v.toLocaleString('en-US',{minimumFractionDigits:precision,maximumFractionDigits:precision});
  }
  function latest(runs,k){
    var scopes=diskKeys.includes(k)?['disk','full']:pingKeys.includes(k)?['daily','latency','full']:['daily','full'];
    return runs.filter(function(r){
      var m=r.metrics&&r.metrics[k];
      return scopes.includes(r.scope)&&typeof r.finished_utc==='string'&&Number.isFinite(Date.parse(r.finished_utc))&&Date.parse(r.finished_utc)<=Date.now()+300000&&m&&Number.isFinite(m.median)&&m.median>=0&&Number.isInteger(m.samples)&&m.samples>0;
    }).sort(function(a,b){return Date.parse(b.finished_utc)-Date.parse(a.finished_utc);})[0];
  }
  function baseline(el,k){
    var v=Number(el.querySelector('[data-live-value]').textContent.replace(/,/g,''));
    var day=el.querySelector('[data-live-date]').textContent.slice(0,10);
    return {v:v,day:day,source:'baseline'};
  }
  function cardReference(profile,k,x){
    var card=document.querySelector('[data-home-benchmark="'+profile+'"]');
    if(!card)return x;
    var el=k==='disk_4k_read_iops'?card.querySelector('[data-disk-metric]'):card.querySelector('[data-daily-metric="'+k+'"]');
    if(!el)return x;
    var date=k==='disk_4k_read_iops'?card.querySelector('[data-disk-date]'):el.parentElement.querySelector('[data-daily-date]');
    var day=date&&date.textContent.slice(0,10);
    var v=Number(el.textContent.replace(/,/g,''));
    return datePattern.test(day||'')&&day>x.day&&Number.isFinite(v)&&v>=0?{v:v,day:day,source:'recorded'}:x;
  }
  function dated(x){return x.day+' UTC'+(x.source==='baseline'?' · initial':x.source==='recorded'?' · recorded':'');}
  function set(el,value){if(el)el.textContent=value;}
  document.querySelectorAll('[data-home-price]').forEach(function(card){
    var p=plan(card.dataset.homePrice);
    if(p&&datePattern.test(p.priceObservedAt||''))set(card.querySelector('[data-price-date]'),'Checked '+p.priceObservedAt);
  });
  Promise.all(profiles.map(function(profile){
    return fetch('/data/benchmarks/'+profile+'/history.json',{cache:'no-cache'})
      .then(function(r){if(!r.ok)throw Error('History unavailable');return r.json();})
      .then(function(d){return Array.isArray(d.runs)?d.runs:[];})
      .catch(function(){return [];});
  })).then(function(histories){
    var data={};var fresh=0;var total=0;
    profiles.forEach(function(profile,i){
      data[profile]={};
      document.querySelectorAll('[data-live-profile="'+profile+'"]').forEach(function(el){
        var k=el.dataset.liveMetric;
        if(!keys.includes(k))return;
        var x=cardReference(profile,k,baseline(el,k));var r=latest(histories[i],k);
        if(r&&r.finished_utc.slice(0,10)>=x.day){
          x={v:r.metrics[k].median,day:r.finished_utc.slice(0,10),source:r.scope};
          fresh++;
        }
        total++;data[profile][k]=x;
        set(el.querySelector('[data-live-value]'),format(k,x.v));
        set(el.querySelector('[data-live-date]'),dated(x));
      });
      document.querySelectorAll('[data-home-benchmark="'+profile+'"]').forEach(function(card){
        card.querySelectorAll('[data-daily-metric]').forEach(function(el){
          var k=el.dataset.dailyMetric,x=data[profile][k];
          if(!x)return;
          set(el,format(k,x.v));
          set(el.parentElement.querySelector('[data-daily-date]'),dated(x));
        });
        // Recommendation cards share a caption outside the individual metric rows.
        var inline=card.querySelector('.lab-inline-metrics');
        if(inline){
          var items=Array.from(inline.querySelectorAll('[data-daily-metric]')).map(function(el){
            return {key:el.dataset.dailyMetric,observation:data[profile][el.dataset.dailyMetric]};
          });
          var caption=inline.querySelector('.lab-inline-caption [data-daily-date]');
          if(items.length&&items.every(function(item){return !!item.observation;})){
            var dates=items.map(function(item){return dated(item.observation);});
            var labels={cpu_single_eps:'CPU single',cpu_all_eps:'CPU all',download_mbps:'Download'};
            set(caption,dates.every(function(date){return date===dates[0];})?dates[0]:items.map(function(item,i){return (labels[item.key]||item.key)+': '+dates[i];}).join(' · '));
          }
        }
        var disk=data[profile].disk_4k_read_iops;
        if(disk){set(card.querySelector('[data-disk-metric]'),format('disk_4k_read_iops',disk.v));set(card.querySelector('[data-disk-date]'),dated(disk));}
      });
    });
    document.querySelectorAll('[data-live-chart]').forEach(function(chart){
      var k=chart.dataset.liveChart;
      var xs=profiles.map(function(p){return data[p][k];});
      if(xs.some(function(x){return !x||!Number.isFinite(x.v);}))return;
      var max=Math.max.apply(null,xs.map(function(x){return x.v;}));
      var labels=chart.querySelectorAll('.lab-bar-label strong');
      var bars=chart.querySelectorAll('.lab-bar-track span');
      xs.forEach(function(x,i){set(labels[i],format(k,x.v));if(bars[i])bars[i].style.width=(max>0?100*x.v/max:0).toFixed(3)+'%';});
      set(chart.querySelector('[data-chart-dates]'),['Hostinger','Vultr','DigitalOcean'].map(function(n,i){return n+': '+dated(xs[i]);}).join(' · '));
    });
    document.querySelectorAll('[data-value-profile]').forEach(function(row){
      var profile=row.dataset.valueProfile,i=profiles.indexOf(profile),p=plan(priceIds[i]),x=data[profile]&&data[profile].cpu_all_eps;
      var price=p&&(i===0?p.renewalPrice:p.price);
      var valid=p&&p.verificationStatus==='verified'&&datePattern.test(p.priceObservedAt||'')&&Number.isFinite(price)&&price>0&&(i===0||['list','monthly-cap'].includes(p.priceType));
      if(!valid||!x){
        set(row.querySelector('[data-value-rate]'),'Not verified');
        set(row.querySelector('[data-value-price-date]'),'Latest quote unavailable');
        set(row.querySelector('[data-value-ratio]'),'Not available');
        set(row.querySelector('[data-value-cpu-date]'),x?dated(x):'No result');
        return;
      }
      set(row.querySelector('[data-value-rate]'),'$'+price.toFixed(2));
      set(row.querySelector('[data-value-price-date]'),p.priceObservedAt+' UTC');
      set(row.querySelector('[data-value-ratio]'),format('cpu_all_eps',x.v/price));
      set(row.querySelector('[data-value-cpu-date]'),dated(x));
    });
    set(document.querySelector('[data-live-benchmark-status]'),'Latest available measurements · '+fresh+'/'+total+' metrics from history · remaining values are dated static references');
  }).catch(function(){ /* Preserve dated static references on unexpected failure. */ });
}());
