// 浏览器原生合成音频：交互音效 + 循环背景/战斗配乐 + 中文语音喊牌，不依赖外部音频资源
import { getCard } from './cards'

let ctx = null
let master = null
let sfxBus = null
let musicBus = null
let enabled = true
let musicEnabled = true
let speechEnabled = true

// 循环配乐状态
let currentTrack = null // 'lobby' | 'battle' | null
let activeSong = 'default' // 'default' 或背包中拥有的紫阶音乐道具 id
let musicTimer = null
let nextNoteTime = 0
let stepIndex = 0
let restoreTimer = null

const LOOKAHEAD = 0.18
const SCHEDULE_MS = 55

// 大厅/休闲背景音乐：C 大调轻快旋律；战斗音乐：A 小调紧凑节奏
const TRACKS = {
  lobby: {
    step: 0.24,
    wave: 'triangle',
    melody: [
      523.25, 0, 659.25, 783.99, 0, 659.25, 587.33, 0,
      523.25, 0, 587.33, 659.25, 0, 783.99, 659.25, 0,
      587.33, 0, 698.46, 880, 0, 783.99, 659.25, 0,
      587.33, 523.25, 0, 440, 0, 523.25, 0, 0,
    ],
    bass: [
      130.81, 0, 0, 0, 196, 0, 0, 0, 174.61, 0, 0, 0, 196, 0, 0, 0,
      146.83, 0, 0, 0, 220, 0, 0, 0, 174.61, 0, 196, 0, 130.81, 0, 0, 0,
    ],
    percussion: false,
  },
  battle: {
    step: 0.185,
    wave: 'square',
    melody: [
      440, 0, 523.25, 440, 587.33, 0, 523.25, 493.88,
      440, 0, 659.25, 587.33, 523.25, 493.88, 440, 0,
      493.88, 0, 587.33, 493.88, 659.25, 0, 587.33, 523.25,
      493.88, 440, 392, 440, 493.88, 0, 523.25, 0,
    ],
    bass: [
      110, 0, 110, 0, 130.81, 0, 110, 0, 98, 0, 98, 0, 110, 0, 123.47, 0,
      110, 0, 110, 0, 146.83, 0, 130.81, 0, 98, 0, 110, 0, 123.47, 0, 130.81, 0,
    ],
    percussion: true,
  },
}

// 祈愿获得的紫阶背景音乐：每首独立的旋律、低音、音色与节奏
export const MUSIC_SONGS = {
  music_starlight: {
    name: '星夜圆舞曲', icon: '🌙', step: 0.28, wave: 'triangle', percussion: false,
    melody: [
      659.25, 0, 783.99, 987.77, 0, 880, 783.99, 0,
      698.46, 0, 880, 1046.5, 0, 987.77, 880, 0,
      783.99, 0, 987.77, 1174.66, 0, 1046.5, 987.77, 0,
      659.25, 783.99, 880, 0, 659.25, 0, 0, 0,
    ],
    bass: [
      164.81, 0, 246.94, 0, 164.81, 0, 246.94, 0,
      174.61, 0, 261.63, 0, 174.61, 0, 261.63, 0,
      196, 0, 293.66, 0, 196, 0, 293.66, 0,
      164.81, 0, 246.94, 0, 164.81, 0, 0, 0,
    ],
  },
  music_sakura: {
    name: '樱花小町', icon: '🌸', step: 0.26, wave: 'sine', percussion: false,
    melody: [
      587.33, 659.25, 0, 783.99, 880, 0, 783.99, 0,
      659.25, 587.33, 0, 523.25, 587.33, 0, 0, 0,
      783.99, 880, 0, 1046.5, 1174.66, 0, 1046.5, 0,
      880, 783.99, 659.25, 0, 587.33, 0, 0, 0,
    ],
    bass: [
      146.83, 0, 0, 220, 0, 0, 196, 0,
      130.81, 0, 0, 196, 0, 0, 146.83, 0,
      196, 0, 0, 293.66, 0, 0, 220, 0,
      146.83, 0, 220, 0, 146.83, 0, 0, 0,
    ],
  },
  music_cyber: {
    name: '霓虹电波', icon: '⚡', step: 0.165, wave: 'sawtooth', percussion: true,
    melody: [
      440, 0, 587.33, 659.25, 0, 587.33, 523.25, 440,
      523.25, 0, 659.25, 783.99, 0, 659.25, 587.33, 0,
      440, 523.25, 659.25, 0, 880, 0, 783.99, 659.25,
      587.33, 0, 523.25, 440, 0, 392, 0, 440,
    ],
    bass: [
      110, 110, 0, 110, 146.83, 0, 110, 0,
      130.81, 130.81, 0, 130.81, 164.81, 0, 130.81, 0,
      110, 110, 0, 110, 146.83, 0, 164.81, 0,
      98, 0, 110, 0, 130.81, 0, 110, 0,
    ],
  },
  music_castle: {
    name: '古堡夜宴', icon: '🕯️', step: 0.34, wave: 'triangle', percussion: false, dark: true,
    melody: [
      293.66, 0, 349.23, 0, 440, 0, 349.23, 0,
      329.63, 0, 392, 0, 493.88, 0, 392, 0,
      293.66, 0, 440, 523.25, 0, 440, 349.23, 0,
      329.63, 0, 293.66, 0, 220, 0, 0, 0,
    ],
    bass: [
      73.42, 0, 0, 0, 110, 0, 0, 0,
      82.41, 0, 0, 0, 123.47, 0, 0, 0,
      73.42, 0, 0, 0, 110, 0, 0, 0,
      65.41, 0, 0, 0, 73.42, 0, 0, 0,
    ],
  },
  music_ocean: {
    name: '深海回响', icon: '🌊', step: 0.36, wave: 'sine', percussion: false, soft: true,
    melody: [
      392, 0, 0, 493.88, 0, 587.33, 0, 0,
      523.25, 0, 0, 587.33, 0, 493.88, 0, 0,
      349.23, 0, 0, 440, 0, 523.25, 0, 0,
      392, 0, 0, 329.63, 0, 392, 0, 0,
    ],
    bass: [
      98, 0, 0, 0, 146.83, 0, 0, 0,
      130.81, 0, 0, 0, 146.83, 0, 0, 0,
      87.31, 0, 0, 0, 130.81, 0, 0, 0,
      98, 0, 0, 0, 82.41, 0, 0, 0,
    ],
  },
  music_carnival: {
    name: '糖果嘉年华', icon: '🍭', step: 0.2, wave: 'square', percussion: true,
    melody: [
      523.25, 659.25, 783.99, 659.25, 523.25, 659.25, 880, 0,
      587.33, 698.46, 880, 698.46, 587.33, 698.46, 987.77, 0,
      659.25, 783.99, 1046.5, 783.99, 659.25, 783.99, 1046.5, 880,
      783.99, 659.25, 587.33, 523.25, 587.33, 659.25, 523.25, 0,
    ],
    bass: [
      130.81, 0, 196, 0, 130.81, 0, 220, 0,
      146.83, 0, 220, 0, 146.83, 0, 246.94, 0,
      164.81, 0, 246.94, 0, 164.81, 0, 261.63, 0,
      130.81, 0, 196, 0, 130.81, 0, 130.81, 0,
    ],
  },
}

export function setMusicSong(songId) {
  activeSong = MUSIC_SONGS[songId] ? songId : 'default'
  if (enabled && musicEnabled && currentTrack) setMusicTrack(currentTrack)
}

export function getMusicSong() {
  return activeSong
}

function ensureCtx() {
  if (typeof window === 'undefined') return null
  const AC = window.AudioContext || window.webkitAudioContext
  if (!AC) return null
  if (!ctx) {
    ctx = new AC()
    master = ctx.createGain()
    master.gain.value = enabled ? 0.95 : 0
    master.connect(ctx.destination)

    sfxBus = ctx.createGain()
    sfxBus.gain.value = 1.15
    sfxBus.connect(master)

    musicBus = ctx.createGain()
    musicBus.gain.value = 0.34
    musicBus.connect(master)
  }
  if (ctx.state === 'suspended') ctx.resume().catch(() => {})
  return ctx
}

export function setSoundEnabled(value) {
  enabled = !!value
  if (master && ctx) master.gain.setTargetAtTime(enabled ? 0.95 : 0, ctx.currentTime, 0.02)
  if (!enabled) {
    stopMusicTimer()
    cancelSpeech()
  } else if (musicEnabled && currentTrack) {
    setMusicTrack(currentTrack)
  }
}

export function setMusicEnabled(value) {
  musicEnabled = !!value
  if (musicEnabled && enabled && currentTrack) setMusicTrack(currentTrack)
  else stopMusicTimer()
}

export function setSpeechEnabled(value) {
  speechEnabled = !!value
  if (!speechEnabled) cancelSpeech()
}

export function unlockAudio() {
  const c = ensureCtx()
  if (!c) return
  if (c.state === 'suspended') {
    c.resume().then(() => {
      nextNoteTime = c.currentTime + 0.05
      scheduler()
    }).catch(() => {})
  } else {
    nextNoteTime = c.currentTime + 0.05
    scheduler()
  }
  warmSpeech()
}

function tone({ freq, to, dur = 0.15, type = 'sine', gain = 0.1, delay = 0, attack = 0.008 }) {
  if (!enabled) return
  const c = ensureCtx()
  if (!c) return
  const t0 = c.currentTime + delay
  const osc = c.createOscillator()
  const g = c.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(Math.max(20, freq), t0)
  if (to) osc.frequency.exponentialRampToValueAtTime(Math.max(20, to), t0 + dur)
  g.gain.setValueAtTime(0.0001, t0)
  g.gain.exponentialRampToValueAtTime(Math.max(0.0002, gain), t0 + attack)
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
  osc.connect(g)
  g.connect(sfxBus)
  osc.start(t0)
  osc.stop(t0 + dur + 0.04)
}

function noise({ dur = 0.3, gain = 0.2, delay = 0, filterType = 'lowpass', from = 1400, to = 120, q = 0.8 }) {
  if (!enabled) return
  const c = ensureCtx()
  if (!c) return
  const len = Math.max(1, Math.floor(c.sampleRate * dur))
  const buf = c.createBuffer(1, len, c.sampleRate)
  const data = buf.getChannelData(0)
  for (let i = 0; i < len; i += 1) data[i] = (Math.random() * 2 - 1) * (1 - i / len)
  const src = c.createBufferSource()
  src.buffer = buf
  const flt = c.createBiquadFilter()
  flt.type = filterType
  flt.Q.value = q
  const t0 = c.currentTime + delay
  flt.frequency.setValueAtTime(Math.max(30, from), t0)
  flt.frequency.exponentialRampToValueAtTime(Math.max(30, to), t0 + dur)
  const g = c.createGain()
  g.gain.setValueAtTime(gain, t0)
  g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur)
  src.connect(flt)
  flt.connect(g)
  g.connect(sfxBus)
  src.start(t0)
}

// ---------------------------------------------------------------- 循环配乐
function musicNote(freq, when, dur, wave, gain) {
  const osc = ctx.createOscillator()
  const flt = ctx.createBiquadFilter()
  const g = ctx.createGain()
  flt.type = 'lowpass'
  flt.frequency.value = wave === 'square' ? 2100 : 3600
  osc.type = wave
  osc.frequency.setValueAtTime(freq, when)
  g.gain.setValueAtTime(0.0001, when)
  g.gain.linearRampToValueAtTime(gain, when + 0.014)
  g.gain.exponentialRampToValueAtTime(0.0001, when + dur)
  osc.connect(flt)
  flt.connect(g)
  g.connect(musicBus)
  osc.start(when)
  osc.stop(when + dur + 0.03)
}

function kick(when) {
  const osc = ctx.createOscillator()
  const g = ctx.createGain()
  osc.type = 'sine'
  osc.frequency.setValueAtTime(155, when)
  osc.frequency.exponentialRampToValueAtTime(42, when + 0.11)
  g.gain.setValueAtTime(0.35, when)
  g.gain.exponentialRampToValueAtTime(0.0001, when + 0.13)
  osc.connect(g)
  g.connect(musicBus)
  osc.start(when)
  osc.stop(when + 0.15)
}

function scheduler() {
  if (!ctx || !enabled || !currentTrack || ctx.state !== 'running') return
  const track = (activeSong !== 'default' && MUSIC_SONGS[activeSong]) || TRACKS[currentTrack]
  if (!track) return
  // 页面后台或刚解锁时避免一次性补发大量过期音符
  if (nextNoteTime < ctx.currentTime - 0.2) nextNoteTime = ctx.currentTime + 0.03
  while (nextNoteTime < ctx.currentTime + LOOKAHEAD) {
    const i = stepIndex % track.melody.length
    const m = track.melody[i]
    const wave = track.dark ? 'sine' : track.wave
    const leadGain = track.soft ? 0.16 : track.wave === 'square' || track.wave === 'sawtooth' ? 0.11 : 0.22
    if (m) musicNote(m, nextNoteTime, track.step * (track.soft ? 1.6 : 0.92), wave, leadGain)
    const b = track.bass[i]
    if (b) musicNote(b, nextNoteTime, track.step * 1.85, 'sine', track.soft ? 0.22 : 0.3)
    if (track.percussion && i % 4 === 0) kick(nextNoteTime)
    nextNoteTime += track.step
    stepIndex += 1
  }
}

function stopMusicTimer() {
  if (musicTimer) {
    window.clearInterval(musicTimer)
    musicTimer = null
  }
}

export function setMusicTrack(track) {
  if (track && !TRACKS[track]) return
  window.clearTimeout(restoreTimer)
  currentTrack = track
  stopMusicTimer()
  if (!track || !enabled || !musicEnabled) return
  // 首次用户手势前不创建 AudioContext，避免浏览器自动播放限制告警
  if (ctx) {
    stepIndex = 0
    nextNoteTime = ctx.currentTime + 0.05
  }
  musicTimer = window.setInterval(scheduler, SCHEDULE_MS)
  scheduler()
}

function playFanfare(won) {
  const keep = currentTrack
  stopMusicTimer()
  window.clearTimeout(restoreTimer)
  if (won) {
    ;[523.25, 659.25, 783.99, 1046.5, 1318.5].forEach((f, i) => {
      tone({ freq: f, dur: 0.42, type: 'triangle', gain: 0.16, delay: i * 0.11 })
    })
    ;[1046.5, 1318.5, 1568, 2093].forEach((f) => {
      tone({ freq: f, dur: 1.15, type: 'sine', gain: 0.09, delay: 0.62 })
    })
    tone({ freq: 261.63, dur: 1.3, type: 'triangle', gain: 0.1, delay: 0.62 })
  } else {
    ;[392, 349.23, 311.13, 261.63, 196].forEach((f, i) => {
      tone({ freq: f, to: f * 0.94, dur: 0.45, type: 'triangle', gain: 0.15, delay: i * 0.16 })
    })
    tone({ freq: 98, dur: 1.1, type: 'sine', gain: 0.12, delay: 0.68 })
  }
  if (keep) {
    restoreTimer = window.setTimeout(() => {
      if (enabled && currentTrack === keep) setMusicTrack(keep)
    }, won ? 2400 : 2000)
  }
}

// ---------------------------------------------------------------- 中文语音喊牌
let zhVoice = null
let speechReady = false

function pickVoice() {
  if (typeof window === 'undefined' || !window.speechSynthesis) return null
  const voices = window.speechSynthesis.getVoices() || []
  zhVoice = voices.find((v) => /zh[-_]CN/i.test(v.lang)) || voices.find((v) => /^zh/i.test(v.lang)) || null
  return zhVoice
}

function warmSpeech() {
  if (speechReady || typeof window === 'undefined' || !window.speechSynthesis) return
  speechReady = true
  pickVoice()
  if (window.speechSynthesis.addEventListener) {
    window.speechSynthesis.addEventListener('voiceschanged', pickVoice)
  }
}

// 斗地主式即时喊话：不排队、不叠词，新事件立刻打断旧播报
let speechToken = 0
let speechTimer = null

export function cancelSpeech() {
  speechToken += 1
  if (speechTimer) {
    window.clearTimeout(speechTimer)
    speechTimer = null
  }
  if (typeof window !== 'undefined' && window.speechSynthesis) {
    try { window.speechSynthesis.cancel() } catch (err) { /* ignore */ }
  }
}

function speak(text) {
  if (!enabled || !speechEnabled || !text || typeof window === 'undefined' || !window.speechSynthesis) return
  warmSpeech()
  speechToken += 1
  const token = speechToken
  if (speechTimer) window.clearTimeout(speechTimer)
  try {
    const synth = window.speechSynthesis
    synth.cancel()
    // Chrome 在 cancel() 后立刻 speak() 偶发丢词，延迟 20ms 并校验令牌防止过期播报
    speechTimer = window.setTimeout(() => {
      speechTimer = null
      if (!enabled || token !== speechToken) return
      try {
        if (synth.paused) synth.resume()
        const u = new SpeechSynthesisUtterance(text)
        u.lang = 'zh-CN'
        u.rate = 1.42
        u.pitch = 1.18
        u.volume = 1
        const v = zhVoice || pickVoice()
        if (v) u.voice = v
        synth.speak(u)
      } catch (err) { /* 浏览器无中文语音包时静默降级 */ }
    }, 20)
  } catch (err) { /* ignore */ }
}

function cardSpeechText(code) {
  const meta = getCard(code)
  if (!meta) return ''
  // 数字牌只喊数字本身，如「7」「8」「9」
  if (meta.type === 'number') return String(meta.value)
  if (meta.code === 'X2') return '翻倍'
  if (meta.type === 'modifier') return String(meta.label || '').replace('+', '加 ')
  return meta.name || meta.label || code
}

export function speakCard(code) {
  speak(cardSpeechText(code))
}

// 状态喊话：只喊动作本身，如「爆牌」「冻结」「停牌」，与斗地主喊「飞机」一致
export function speakStatus(text) {
  speak(text)
}

// ---------------------------------------------------------------- 交互音效
const SOUNDS = {
  click: () => {
    tone({ freq: 540, to: 820, dur: 0.07, type: 'triangle', gain: 0.11 })
  },
  draw: () => {
    noise({ dur: 0.075, gain: 0.11, filterType: 'highpass', from: 2600, to: 1300 })
    tone({ freq: 420, to: 720, dur: 0.09, type: 'triangle', gain: 0.11 })
  },
  stay: () => {
    tone({ freq: 240, to: 170, dur: 0.14, type: 'sine', gain: 0.12 })
  },
  bust: () => {
    // 低通噪声爆炸 + 高频碎裂 + 下坠锯齿波，营造“砰”的爆牌反馈
    noise({ dur: 0.6, gain: 0.46, filterType: 'lowpass', from: 1800, to: 70, q: 0.7 })
    noise({ dur: 0.2, gain: 0.25, filterType: 'highpass', from: 2400, to: 900, delay: 0.015 })
    tone({ freq: 150, to: 32, dur: 0.62, type: 'sawtooth', gain: 0.24 })
    tone({ freq: 76, to: 26, dur: 0.5, type: 'square', gain: 0.13, delay: 0.04 })
  },
  freeze: () => {
    // 结冰：高频冰晶叮当 + 寒风扫频 + 冰层凝结的脆响
    noise({ dur: 0.5, gain: 0.14, filterType: 'highpass', from: 7000, to: 2600 })
    ;[2093, 2637, 3136, 4186].forEach((f, i) => {
      tone({ freq: f, to: f * 0.92, dur: 0.34, type: 'sine', gain: 0.08, delay: i * 0.055 })
    })
    tone({ freq: 880, to: 190, dur: 0.6, type: 'triangle', gain: 0.1, delay: 0.06 })
    noise({ dur: 0.1, gain: 0.22, filterType: 'bandpass', from: 3400, to: 900, delay: 0.24 })
  },
  ice: () => SOUNDS.freeze(),
  flip3: () => {
    ;[523.25, 659.25, 783.99].forEach((f, i) => {
      tone({ freq: f, to: f * 1.18, dur: 0.12, type: 'square', gain: 0.09, delay: i * 0.075 })
    })
  },
  secondChance: () => {
    ;[659.25, 987.77, 1318.5].forEach((f, i) => {
      tone({ freq: f, dur: 0.2, type: 'triangle', gain: 0.12, delay: i * 0.06 })
    })
  },
  shieldBomb: () => {
    // 引信滋滋 + 炸弹下坠，0.4s 后爆炸并伴随护罩碎裂声
    noise({ dur: 0.34, gain: 0.07, filterType: 'highpass', from: 5200, to: 9000, delay: 0.02 })
    tone({ freq: 880, to: 210, dur: 0.38, type: 'sine', gain: 0.09 })
    noise({ dur: 0.62, gain: 0.4, filterType: 'lowpass', from: 1600, to: 60, delay: 0.4 })
    tone({ freq: 140, to: 28, dur: 0.5, type: 'sawtooth', gain: 0.2, delay: 0.4 })
    noise({ dur: 0.26, gain: 0.18, filterType: 'highpass', from: 4200, to: 1400, delay: 0.43 })
  },
  seven: () => {
    ;[523.25, 659.25, 783.99, 1046.5, 1318.5, 1568].forEach((f, i) => {
      tone({ freq: f, dur: 0.32, type: 'triangle', gain: 0.14, delay: i * 0.085 })
    })
    noise({ dur: 0.7, gain: 0.07, filterType: 'highpass', from: 5000, to: 9000, delay: 0.3 })
  },
  win: () => playFanfare(true),
  lose: () => playFanfare(false),
  bean: () => {
    ;[1318.5, 1760, 2093].forEach((f, i) => {
      tone({ freq: f, dur: 0.2, type: 'sine', gain: 0.12, delay: i * 0.055 })
    })
  },
  roundEnd: () => {
    ;[440, 554.37, 659.25].forEach((f, i) => {
      tone({ freq: f, dur: 0.24, type: 'triangle', gain: 0.1, delay: i * 0.07 })
    })
  },
  error: () => {
    tone({ freq: 190, to: 130, dur: 0.18, type: 'sawtooth', gain: 0.09 })
  },
}

export function playSound(name, delay = 0) {
  if (!enabled) return
  const fn = SOUNDS[name]
  if (!fn) return
  const run = () => {
    if (!enabled) return
    ensureCtx()
    fn()
  }
  if (delay > 0) window.setTimeout(run, delay * 1000)
  else run()
}
