'use strict';
const $ = id => document.getElementById(id);
const rate = 24000;
const localKey = document.querySelector('meta[name="local-key"]').content;
let ready = false, busy = false, voices = [], voice = '', samples, source, context, resultURL;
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
  $('register').disabled = busy || !samples || !$('name').value.trim() || !$('consent').checked;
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

function showVoices() {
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
    desc.textContent = v.seconds.toFixed(1) + '초  ·  ' + new Date(v.modified*1000).toLocaleDateString('ko-KR');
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
    notify('목소리를 보관함에 저장했어요. 이제 문장을 입력해 보세요.');
  }
  if (state.action === 'install') notify('모델 설치를 마쳤어요. 이제 오프라인으로 사용할 수 있어요.');
  if (state.action === 'speak') await audioResult();
  await refresh();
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
        lastVoice = voices.find(v => v.id === voice)?.name;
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
$('speak').onclick = () => run({action:'speak', voice, text:$('text').value.trim(),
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
  samples = null;
  $('consent').checked = false;
  $('file').value = '';
  $('drop').hidden = false;
  $('clip').hidden = true;
  sync();
}
$('clear').onclick = clearClip;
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
  $('from').textContent = start.toFixed(2) + '초';
  $('length').textContent = duration.toFixed(2) + '초';
  const canvas = $('wave'), ctx = canvas.getContext('2d');
  const width = canvas.width, mid = canvas.height/2;
  ctx.clearRect(0,0,width,mid*2);
  ctx.fillStyle = '#c8f2e7';
  ctx.fillRect(width*start/total, 0, width*duration/total, mid*2);
  for (let i=0; i<width; i+=6) {
    let peak = 0;
    for (let j=Math.floor(i*samples.length/width); j<(i+6)*samples.length/width; j++) {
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
async function loadFile(file) {
  if (!file || busy) return;
  clearClip();
  busy = true;
  sync();
  notify('녹음을 읽고 있어요.');
  try {
    if (file.size > 60000000) throw Error('60 MB 이하의 파일을 선택해 주세요.');
    const decoder = new OfflineAudioContext(1,1,rate);
    const audio = await decoder.decodeAudioData(await file.arrayBuffer()).catch(() => null);
    if (!audio) throw Error('파일을 읽을 수 없어요. WAV 또는 MP3 파일로 바꿔 보세요.');
    if (audio.duration < 3) throw Error('3초 이상의 녹음을 선택해 주세요.');
    samples = new Float32Array(audio.length);
    for (let c=0; c<audio.numberOfChannels; c++) {
      const data = audio.getChannelData(c);
      for (let i=0; i<data.length; i++) samples[i] += data[i] / audio.numberOfChannels;
    }
    $('filename').textContent = file.name;
    $('duration').max = Math.min(10, Math.floor(audio.duration*100)/100);
    $('duration').value = Math.min(7, Number($('duration').max));
    $('start').value = 0;
    $('clip').hidden = false;
    $('drop').hidden = true;
    clipChanged();
    notify();
  } catch (e) { notify(e.message, true); }
  finally { busy = false; sync(); }
}
$('drop').onclick = () => $('file').click();
$('file').onchange = () => loadFile($('file').files[0]);
for (const event of ['dragover','drop']) document.addEventListener(event, e => e.preventDefault());
$('drop').ondragover = () => $('drop').classList.add('over');
$('drop').ondragleave = () => $('drop').classList.remove('over');
$('drop').ondrop = e => { $('drop').classList.remove('over'); loadFile(e.dataTransfer.files[0]); };
$('register').onclick = () => {
  const pcm = Int16Array.from(selection(), s => Math.round(Math.min(1, Math.max(-1,s)) * 32767));
  const bytes = new Uint8Array(pcm.buffer);
  let raw = '';
  for (let offset=0; offset<bytes.length; offset+=8192) {
    raw += String.fromCharCode(...bytes.subarray(offset,offset+8192));
  }
  run({action:'register', name:$('name').value.trim(), consent:$('consent').checked, pcm:btoa(raw)});
};

refresh().then(job => {
  tab(!!voices.length);
  if (job.state === 'running') return run(null, job.id);
  if (job.state === 'done' && job.action === 'speak') return audioResult();
}).catch(e => notify(e.message, true));
