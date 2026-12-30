// 极简合成音效：全部用 Web Audio API 实时合成，不依赖任何音频资源文件

let ctx = null
let master = null
let enabled = true

function ensureCtx() {
  if (typeof window === 'undefined') return null
  const AC = window.AudioContext || window.webkitAudioContext
  if (!AC) return null
  if (!ctx) {
    ctx = new AC()
    master = ctx.createGain()
    master.gain.value = enabled ? 0.82 : 0
    master.connect(ctx.destination)
  }
  if (ctx.state === 'suspended') ctx.resume().catch(() => {})
  return ctx
}

export function setSoundEnabled(value) {
  enabled = !!value
  if (master && ctx) master.gain.setTargetAtTime(enabled ? 0.82 : 0, ctx.currentTime, 0.02)
}

export function unlockAudio() {
  ensureCtx()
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
  g.connect(master)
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
  g.connect(master)
  src.start(t0)
}

const SOUNDS = {
  click: () => {
    tone({ freq: 540, to: 820, dur: 0.06, type: 'triangle', gain: 0.07 })
  },
  draw: () => {
    noise({ dur: 0.065, gain: 0.075, filterType: 'highpass', from: 2600, to: 1300 })
    tone({ freq: 420, to: 660, dur: 0.075, type: 'triangle', gain: 0.065 })
  },
  stay: () => {
    tone({ freq: 240, to: 170, dur: 0.12, type: 'sine', gain: 0.08 })
  },
  bust: () => {
    // 低通噪声爆炸 + 高频碎裂 + 下坠锯齿波，营造“砰”的爆牌反馈
    noise({ dur: 0.6, gain: 0.4, filterType: 'lowpass', from: 1800, to: 70, q: 0.7 })
    noise({ dur: 0.2, gain: 0.22, filterType: 'highpass', from: 2400, to: 900, delay: 0.015 })
    tone({ freq: 150, to: 32, dur: 0.62, type: 'sawtooth', gain: 0.2 })
    tone({ freq: 76, to: 26, dur: 0.5, type: 'square', gain: 0.11, delay: 0.04 })
  },
  freeze: () => {
    ;[1568, 1245, 988, 784].forEach((f, i) => {
      tone({ freq: f, to: f * 0.8, dur: 0.3, type: 'sine', gain: 0.085, delay: i * 0.055 })
    })
    noise({ dur: 0.25, gain: 0.04, filterType: 'highpass', from: 5000, to: 2500 })
  },
  flip3: () => {
    ;[523.25, 659.25, 783.99].forEach((f, i) => {
      tone({ freq: f, to: f * 1.18, dur: 0.1, type: 'square', gain: 0.06, delay: i * 0.075 })
    })
  },
  secondChance: () => {
    ;[659.25, 987.77, 1318.5].forEach((f, i) => {
      tone({ freq: f, dur: 0.18, type: 'triangle', gain: 0.085, delay: i * 0.06 })
    })
  },
  seven: () => {
    ;[523.25, 659.25, 783.99, 1046.5, 1318.5, 1568].forEach((f, i) => {
      tone({ freq: f, dur: 0.3, type: 'triangle', gain: 0.105, delay: i * 0.085 })
    })
    noise({ dur: 0.7, gain: 0.055, filterType: 'highpass', from: 5000, to: 9000, delay: 0.3 })
  },
  win: () => {
    ;[523.25, 659.25, 783.99, 1046.5, 1318.5].forEach((f, i) => {
      tone({ freq: f, dur: 0.36, type: 'triangle', gain: 0.1, delay: i * 0.11 })
    })
    ;[1046.5, 1318.5, 1568, 2093].forEach((f) => {
      tone({ freq: f, dur: 0.85, type: 'sine', gain: 0.06, delay: 0.62 })
    })
  },
  lose: () => {
    ;[392, 329.63, 261.63, 196].forEach((f, i) => {
      tone({ freq: f, to: f * 0.93, dur: 0.36, type: 'triangle', gain: 0.085, delay: i * 0.14 })
    })
  },
  bean: () => {
    ;[1318.5, 1760, 2093].forEach((f, i) => {
      tone({ freq: f, dur: 0.18, type: 'sine', gain: 0.085, delay: i * 0.055 })
    })
  },
  roundEnd: () => {
    ;[440, 554.37, 659.25].forEach((f, i) => {
      tone({ freq: f, dur: 0.22, type: 'triangle', gain: 0.065, delay: i * 0.07 })
    })
  },
  error: () => {
    tone({ freq: 190, to: 130, dur: 0.16, type: 'sawtooth', gain: 0.06 })
  },
}

export function playSound(name, delay = 0) {
  if (!enabled) return
  const fn = SOUNDS[name]
  if (!fn) return
  if (delay > 0) {
    window.setTimeout(() => {
      if (enabled) fn()
    }, delay * 1000)
  } else {
    ensureCtx()
    fn()
  }
}
