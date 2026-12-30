'use strict';
const $ = id => document.getElementById(id);
const rate = 24000;
const localKey = document.querySelector('meta[name="local-key"]').content;
let ready = false, busy = false, voices = [], voice = '', samples, source, context, resultURL;
let queue = [], index = -1;
const batchLimit = 12, profileLimit = 32;
let lastScript = '', lastVoice = '';
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const faces = ['동그란 눈', '윙크', '반짝이는 눈', '헤드폰', '놀란 표정', '활짝 웃는 표정'];

function chooseFace(i) {
  $('cat').src = '/EshySiam_0' + i + '.png';
  $('cat').alt = '에쉬샴 · ' + faces[i-1];
  document.cookie = 'face=' + i + '; SameSite=Strict; Max-Age=31536000; Path=/';
  for (const [n, button] of Array.from($('options').children).entries()) {
    button.setAttribute('aria-pressed', n + 1 === i);
  }
}
faces.forEach((label, n) => {
  const b = document.createElement('button');
  const img = new Image();
  img.src = '/EshySiam_0' + (n + 1) + '.png';
  img.alt = label;
  b.append(img);
  b.onclick = () => { chooseFace(n + 1); $('faces').close(); };
  $('options').append(b);
});
chooseFace(Number(document.cookie.match(/(?:^|; )face=([1-6])(?:;|$)/)?.[1] || 4));
$('character').onclick = () => $('faces').showModal();
$('help').onclick = () => $('guide').showModal();
document.querySelectorAll('.close').forEach(b => b.onclick = () => b.closest('dialog').close());
for (let n=0; n<61; n++) {
  const bar = document.createElement('i');
  bar.style.height = 6 + (Math.cos(n*0.19)**2 * 52 + 17) * (Math.sin(n*1.27)**2) + 'px';
  $('waves').append(bar);
}

async function api(path, body) {
  const opts = {headers: {'X-Local-Key': localKey}};
  if (body) {
    opts.method = 'POST';
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  let res;
  try { res = await fetch('/api/' + path, opts); }
  catch { throw Error('프로그램에 연결할 수 없어요. 실행 창이 열려 있는지 확인해 주세요.'); }
  if (!res.ok) throw Error((await res.json()).error || '요청을 처리할 수 없어요. 화면을 새로 고쳐 주세요.');
  return path === 'audio' ? res.blob() : res.json();
}

function notify(text = '', error = false) {
  $('message').hidden = !text;
  $('message').classList.toggle('error', error);
  $('message').textContent = text;
  if (text && $('message').getBoundingClientRect().top < 0) $('message').scrollIntoView({block:'center'});
}

function tab(library) {
  stopPreview();
  $('libraryPane').hidden = !library;
  $('newPane').hidden = library;
  $('newTab').setAttribute('aria-pressed', !library);
  $('libraryTab').setAttribute('aria-pressed', library);
}
$('newTab').onclick = () => tab(false);
$('libraryTab').onclick = () => tab(true);

function sync() {
  $('install').hidden = ready;
  $('intro').textContent = ready ? '목소리를 고르고, 들려주고 싶은 이야기를 적어 보세요.' :
    '처음 한 번 모델을 설치하면 인터넷 없이도 사용할 수 있어요.';
  $('chars').textContent = $('text').value.length;
  $('intensity').textContent = $('express').value + '%';
  $('pause').textContent = $('gap').value + '초';
  $('count').textContent = voices.length;
  const active = voices.find(v => v.id === voice);
  $('selected').textContent = active ? '선택한 목소리  ·  ' + active.name : '먼저 목소리를 만들어 주세요.';
  const dest = voices.find(v => v.id === $('target').value);
  $('nameLabel').hidden = $('name').hidden = !!dest;
  $('tip').textContent = dest ? dest.durations.length + ' / 32개 저장됨 · 같은 사람의 다른 녹음을 골라 주세요.' :
    '같은 사람의 녹음을 여러 개 선택할 수 있어요.';
  $('saveTitle').textContent = dest ? '기존 목소리에 추가' : '목소리 저장';
  $('append').hidden = !active;
  $('append').disabled = busy || (active && active.durations.length >= profileLimit);
  $('register').disabled = busy || !queue.length || (!dest && !$('name').value.trim()) || !$('consent').checked;
  $('add').disabled = busy || queue.length >= batchLimit;
  $('queue').querySelectorAll('button').forEach(b => b.disabled = busy);
  $('target').disabled = $('reference').disabled = busy;
  $('summary').textContent = '녹음 ' + queue.length + '개 · ' +
    queue.reduce((sum, c) => sum + c.duration, 0).toFixed(1) + '초';
  $('speak').disabled = busy || !active || !$('text').value.trim();
  for (const id of ['install','drop','clear','file','start','duration','preview','name','consent']) {
    $(id).disabled = busy;
  }
  $('voices').querySelectorAll('button').forEach(b => b.disabled = busy);
  document.querySelectorAll('input[type=range]').forEach(slider => {
    slider.style.setProperty('--fill', ((slider.value-slider.min) / (slider.max-slider.min || 1) * 100) + '%');
  });
}
for (const id of ['name','consent','express','gap','text']) $(id).oninput = sync;
$('example').onclick = () => {
  if ($('text').value && !confirm('작성한 내용을 예문으로 바꿀까요?')) return;
  $('text').value = '안녕하세요. 오늘도 좋은 하루 보내세요.';
  sync();
};

$('target').onchange = () => { $('consent').checked = false; sync(); };
$('append').onclick = () => {
  $('target').value = voice;
  $('target').onchange();
  tab(false);
  $('target').scrollIntoView({block:'nearest'});
};
function showVoices() {
  const prev = $('target').value;
  $('target').replaceChildren(new Option('새 목소리 만들기', ''));
  for (const v of voices) $('target').add(new Option(v.name + '에 추가', v.id));
  if (voices.some(v => v.id === prev)) $('target').value = prev;
  const active = voices.find(v => v.id === voice);
  const multi = active && active.durations.length > 1;
  $('compare').hidden = !multi;
  $('reference').replaceChildren(new Option('통합 음색', ''));
  if (multi) {
    $('reference').options[0].text = '통합 음색 · 녹음 ' + active.durations.length + '개';
    active.durations.forEach((d, i) => $('reference').add(new Option(
      '녹음 ' + (i+1) + ' · ' + d.toFixed(1) + '초' + (i === active.anchor ? ' (대표 구간)' : ''), i)));
  }
  $('voices').replaceChildren();
  if (!voices.length) $('voices').textContent = '아직 저장된 목소리가 없어요.';
  for (const v of voices) {
    const row = document.createElement('div');
    row.className = 'row';
    const b = document.createElement('button');
    b.className = 'voice';
    b.setAttribute('aria-pressed', v.id === voice);
    const name = document.createElement('b');
    name.textContent = v.name;
    const desc = document.createElement('small');
    desc.textContent = '녹음 ' + v.durations.length + '개 · ' + v.seconds.toFixed(1) + '초  ·  ' + new Date(v.modified*1000).toLocaleDateString('ko-KR');
    b.append(name, desc);
    b.onclick = () => { voice = v.id; showVoices(); sync(); };
    const del = document.createElement('button');
    del.className = 'plain';
    del.textContent = '삭제';
    del.setAttribute('aria-label', v.name + ' 삭제');
    del.onclick = () => {
      if (confirm('‘' + v.name + '’ 목소리를 이 PC에서 삭제할까요? 복구할 수 없어요.')) run({action:'delete', voice:v.id});
    };
    row.append(b, del);
    $('voices').append(row);
  }
}
async function refresh() {
  const state = await api('state');
  ready = state.ready;
  voices = state.voices;
  if (!voices.some(v => v.id === voice)) voice = voices[0]?.id || '';
  showVoices();
  sync();
  return state.job;
}

async function follow(id) {
  $('work').hidden = false;
  $('work').scrollIntoView({block:'nearest'});
  $('cancel').disabled = false;
  let state;
  do {
    state = await api('status');
    if (state.id !== id) throw Error('다른 창에서 새 작업을 시작했어요. 새로 고쳐 주세요.');
    $('percent').textContent = Math.floor(state.percent) + '%';
    $('phase').textContent = state.message;
    $('progress').value = state.percent;
    if (state.state === 'running') await wait(450);
  } while (state.state === 'running');
  if (state.state !== 'done') throw Error(state.message);
  if (state.action === 'register') {
    voice = state.voice;
    clearClip();
    $('name').value = '';
    tab(true);
    $('target').value = '';
    notify('녹음 ' + state.added + '개 저장 · 총 ' + state.count + '개' +
      (state.skipped ? ' · 중복 ' + state.skipped + '개 제외' : '') + ' · 이제 문장을 입력해 보세요.');
  }
  if (state.action === 'install') notify('모델 설치를 마쳤어요. 이제 오프라인으로 사용할 수 있어요.');
  if (state.action === 'speak') await audioResult();
  const prevRef = $('reference').value;
  await refresh();
  if (state.action === 'speak') $('reference').value = prevRef;
  if (!voices.length) tab(false);
}
async function audioResult() {
  const blob = await api('audio');
  if (resultURL) URL.revokeObjectURL(resultURL);
  resultURL = URL.createObjectURL(blob);
  $('audio').src = $('download').href = resultURL;
  $('download').download = '소리결_AI_' + Date.now() + '.wav';
  $('spoken').textContent = [lastVoice, lastScript].filter(Boolean).join('  ·  ');
  $('result').hidden = false;
  $('result').scrollIntoView({block:'nearest'});
}
async function run(request, resume) {
  if (busy) return;
  if (!resume && !ready && !['install','delete'].includes(request.action) &&
      !confirm('한국어 모델 약 1.56 GB를 먼저 설치하고 계속할까요?')) return;
  busy = true;
  stopPreview();
  $('audio').pause();
  notify();
  sync();
  try {
    if (resume) await follow(resume);
    else {
      if (!ready && !['install','delete'].includes(request.action)) await follow((await api('run', {action:'install'})).id);
      if (request.action === 'speak') {
        lastScript = request.text;
        lastVoice = voices.find(v => v.id === voice)?.name +
          ($('compare').hidden ? '' : ' · ' + $('reference').selectedOptions[0].text);
      }
      await follow((await api('run', request)).id);
    }
  } catch (e) { notify(e.message, true); }
  finally { busy = false; $('work').hidden = true; sync(); }
}

$('install').onclick = () => run({action:'install'});
$('cancel').onclick = async () => {
  $('cancel').disabled = true;
  try { await api('cancel', {}); } catch (e) { notify(e.message, true); }
};
$('quit').onclick = async () => {
  if (!confirm('작업을 종료할까요? 저장하지 않은 결과는 사라져요.')) return;
  try { await api('quit', {}); } catch (e) { return notify(e.message, true); }
  document.body.textContent = '소리결을 종료했어요. 이 창을 닫으셔도 됩니다.';
};
$('speak').onclick = () => run({action:'speak', voice, example:$('reference').value === '' ? null : Number($('reference').value), text:$('text').value.trim(),
                                 express:Number($('express').value)/100, gap:Number($('gap').value)});

function selection() {
  const start = Math.round(rate * $('start').value);
  return samples.subarray(start, start + Math.round(rate * $('duration').value));
}
function stopPreview() {
  if (source) { source.onended = null; source.stop(); source = null; }
  $('preview').textContent = '선택 구간 듣기';
}
function clearClip() {
  stopPreview();
  queue = [];
  index = -1;
  $('queue').replaceChildren();
  $('batch').hidden = true;
  samples = null;
  $('consent').checked = false;
  $('file').value = '';
  $('drop').hidden = false;
  $('clip').hidden = true;
  sync();
}

$('preview').onclick = async () => {
  if (source) return stopPreview();
  $('audio').pause();
  context ??= new AudioContext();
  await context.resume();
  const x = selection();
  const buffer = context.createBuffer(1, x.length, rate);
  buffer.copyToChannel(x, 0);
  source = context.createBufferSource();
  source.buffer = buffer;
  source.connect(context.destination);
  source.onended = () => { source = null; $('preview').textContent = '선택 구간 듣기'; };
  source.start();
  $('preview').textContent = '듣기 중지';
};
$('audio').onplay = stopPreview;
function clipChanged() {
  stopPreview();
  const total = samples.length / rate;
  const duration = Number($('duration').value);
  $('start').max = Math.floor((total - duration + 1e-8)*100)/100;
  const start = Number($('start').value);
  const item = queue[index];
  item.start = start;
  item.duration = duration;
  item.pcm = encode(selection());
  $('queue').children[index].lastChild.textContent = duration.toFixed(2) + '초';
  $('from').textContent = start.toFixed(2) + '초';
  $('length').textContent = duration.toFixed(2) + '초';
  const canvas = $('wave'), ctx = canvas.getContext('2d');
  const width = canvas.width, mid = canvas.height/2;
  ctx.clearRect(0,0,width,mid*2);
  ctx.fillStyle = '#c8f2e7';
  ctx.fillRect(width*start/total, 0, width*duration/total, mid*2);
  for (let i=0; i<width; i+=6) {
    let peak = 0;
    for (let j=Math.floor(i*samples.length/width); j<Math.min(samples.length, (i+6)*samples.length/width); j++) {
      peak = Math.max(peak, Math.abs(samples[j]));
    }
    const height = Math.min(mid, 2 + 62 * peak);
    const t = i * total/width;
    ctx.fillStyle = t >= start && t < start + duration ? '#087d70' : '#99afab';
    ctx.fillRect(i, mid-height, 4, height*2);
  }
  sync();
}
$('start').oninput = $('duration').oninput = clipChanged;
function encode(x) {
  const pcm = Int16Array.from(x, s => Math.round(Math.min(1, Math.max(-1,s)) * 32767));
  const bytes = new Uint8Array(pcm.buffer);
  let raw = '';
  for (let offset=0; offset<bytes.length; offset+=8192) {
    raw += String.fromCharCode(...bytes.subarray(offset,offset+8192));
  }
  return btoa(raw);
}

async function decode(file) {
  if (file.size > 60000000) throw Error('파일당 60 MB까지 가능해요.');
  const decoder = new OfflineAudioContext(1,1,rate);
  const audio = await decoder.decodeAudioData(await file.arrayBuffer()).catch(() => null);
  if (!audio) throw Error('읽을 수 없어요. WAV 또는 MP3로 바꿔 보세요.');
  if (audio.length < 3 * rate) throw Error('녹음이 3초보다 짧아요.');
  const x = new Float32Array(audio.length);
  for (let c=0; c<audio.numberOfChannels; c++) {
    const data = audio.getChannelData(c);
    for (let i=0; i<data.length; i++) x[i] += data[i] / audio.numberOfChannels;
  }
  return x;
}

// Prefer a continuous stretch with fewer quiet or clipped frames. This is not diarization.
function autoRange(x) {
  const duration = Math.min(7, Math.floor(x.length*100/rate)/100);
  const step = rate/10, span = Math.floor(duration*10);
  const frames = new Float32Array(Math.floor(x.length/step));
  let max = 0;
  for (let i=0; i<frames.length; i++) {
    let energy = 0, clipped = 0;
    for (let j=i*step; j<(i+1)*step; j++) {
      energy += x[j]*x[j];
      if (Math.abs(x[j]) > .995) clipped++;
    }
    frames[i] = Math.sqrt(energy/step) * (clipped > step/20 ? .1 : 1);
    max = Math.max(max, frames[i]);
  }
  let score = 0, best = -1, start = 0;
  const threshold = Math.max(.004, max*.1);
  for (let i=0; i<frames.length; i++) {
    frames[i] = Math.min(1, frames[i] / threshold);
    score += frames[i];
    if (i >= span) score -= frames[i-span];
    if (i >= span-1 && score > best + .0001) {
      best = score;
      start = (i-span+1)/10;
    }
  }
  return {start, duration};
}

function showQueue() {
  $('queue').replaceChildren();
  queue.forEach((item, i) => {
    const b = document.createElement('button');
    b.setAttribute('aria-pressed', i === index);
    const title = document.createElement('span');
    title.textContent = (i+1) + '. ' + item.file.name;
    const length = document.createElement('small');
    length.textContent = item.duration.toFixed(2) + '초';
    b.append(title,length);
    b.onclick = () => selectItem(i);
    $('queue').append(b);
  });
  $('batch').hidden = !queue.length;
  $('drop').hidden = !!queue.length;
}
function display(i, x) {
  index = i;
  samples = x;
  const item = queue[i];
  showQueue();
  $('filename').textContent = item.file.name;
  $('duration').max = Math.min(10, Math.floor(x.length*100/rate)/100);
  $('duration').value = item.duration;
  $('start').max = Math.floor((x.length/rate - item.duration + 1e-8)*100)/100;
  $('start').value = item.start;
  $('clip').hidden = false;
  clipChanged();
}
async function selectItem(i) {
  if (busy || i === index) return;
  busy = true;
  stopPreview();
  sync();
  try { display(i, await decode(queue[i].file)); }
  catch (e) { notify(e.message, true); }
  finally { busy = false; sync(); }
}
$('clear').onclick = () => {
  stopPreview();
  queue.splice(index, 1);
  $('consent').checked = false;
  if (!queue.length) return clearClip();
  const next = Math.min(index, queue.length-1);
  index = -1;
  samples = null;
  $('clip').hidden = true;
  showQueue();
  selectItem(next);
};
async function loadFiles(list) {
  const files = Array.from(list);
  if (!files.length || busy) return;
  $('file').value = '';
  if (queue.length + files.length > batchLimit) return notify('한 번에 최대 12개예요. 나머지는 저장한 뒤 추가해 주세요.', true);
  busy = true;
  stopPreview();
  $('consent').checked = false;
  sync();
  const failures = [], firstNew = queue.length;
  let firstAudio;
  try {
    for (const [n,file] of files.entries()) {
      notify('녹음 확인 중 · ' + (n+1) + ' / ' + files.length);
      try {
        const x = await decode(file);
        const {start, duration} = autoRange(x);
        const from = Math.round(rate*start);
        const pcm = encode(x.subarray(from,from+Math.round(rate*duration)));
        if (queue.some(item => item.pcm === pcm)) throw Error('같은 구간이 이미 목록에 있어요.');
        queue.push({file,start,duration,pcm});
        firstAudio ??= x;
      } catch(e) { failures.push(file.name + ' · ' + e.message); }
    }
    if (firstAudio) display(firstNew, firstAudio);
    notify(failures.join(' / '), !!failures.length);
  } finally { busy = false; sync(); }
}
$('drop').onclick = $('add').onclick = () => $('file').click();
$('file').onchange = () => loadFiles($('file').files);
for (const event of ['dragover','drop']) document.addEventListener(event, e => e.preventDefault());
for (const el of [$('drop'), $('batch'), $('clip')]) {
  el.ondragover = () => el.classList.add('over');
  el.ondragleave = () => el.classList.remove('over');
  el.ondrop = e => { el.classList.remove('over'); loadFiles(e.dataTransfer.files); };
}
$('register').onclick = () => {
  run({action:'register', name:$('name').value.trim(), target:$('target').value || null,
    consent:$('consent').checked, clips:queue.map(item => item.pcm)});
};

refresh().then(job => {
  tab(!!voices.length);
  if (job.state === 'running') return run(null, job.id);
  if (job.state === 'done' && job.action === 'speak') return audioResult();
}).catch(e => notify(e.message, true));
