// 紫阶外观道具目录（与后端 COSMETIC_ITEMS 对应）：背景音乐、牌面样式、牌桌背景、聊天气泡
// 默认样式免费常驻；其余通过星辉祈愿以紫阶概率获得，重复返还 40 钻石
export const COSMETIC_CATEGORIES = [
  { id: 'music', name: '背景音乐', default: 'default', default_name: '经典牌桌配乐', icon: '🎵' },
  { id: 'card', name: '牌面样式', default: 'default', default_name: '经典牌面', icon: '🃏' },
  { id: 'table', name: '牌桌背景', default: 'default', default_name: '经典牌桌', icon: '🖼️' },
  { id: 'bubble', name: '聊天气泡', default: 'default', default_name: '经典气泡', icon: '💬' },
]

export const COSMETIC_ITEMS = [
  { id: 'music_starlight', category: 'music', name: '星夜圆舞曲', icon: '🌙', desc: '温柔的三拍子星光旋律' },
  { id: 'music_sakura', category: 'music', name: '樱花小町', icon: '🌸', desc: '和风五声音阶，落樱纷纷' },
  { id: 'music_cyber', category: 'music', name: '霓虹电波', icon: '⚡', desc: '合成器脉冲，夜色霓虹' },
  { id: 'music_castle', category: 'music', name: '古堡夜宴', icon: '🕯️', desc: '低沉管风琴与神秘钟摆' },
  { id: 'music_ocean', category: 'music', name: '深海回响', icon: '🌊', desc: '空灵舒缓的潮汐泛音' },
  { id: 'music_carnival', category: 'music', name: '糖果嘉年华', icon: '🍭', desc: '跳跃欢快的游园小调' },
  { id: 'card_spider', category: 'card', name: '蜘蛛纸牌', icon: '🕷️', desc: '墨绿绒布与蛛网暗纹' },
  { id: 'card_dark', category: 'card', name: '暗夜哥特', icon: '🌑', desc: '黑金蕾丝与蝙蝠纹章' },
  { id: 'card_sakura', category: 'card', name: '樱吹雪', icon: '🌸', desc: '粉白和纸与飘落花瓣' },
  { id: 'card_cyber', category: 'card', name: '霓虹电路', icon: '⚡', desc: '赛博蓝紫与发光线路' },
  { id: 'card_luxury', category: 'card', name: '鎏金典藏', icon: '👑', desc: '象牙白金与王冠浮雕' },
  { id: 'table_sakura', category: 'table', name: '浪漫樱花', icon: '🌸', desc: '落樱纷飞，绯色庭院的温柔牌局' },
  { id: 'table_jungle', category: 'table', name: '原始丛林', icon: '🌿', desc: '藤蔓萤火交织的远古密林' },
  { id: 'table_beasts', category: 'table', name: '四神兽', icon: '🐉', desc: '青龙白虎朱雀玄武，四方神兽镇守牌桌' },
  { id: 'table_ocean', category: 'table', name: '深海秘境', icon: '🌊', desc: '珊瑚微光与上升气泡的海底宫殿' },
  { id: 'table_cyber', category: 'table', name: '霓虹幻境', icon: '⚡', desc: '赛博霓虹与全息电路铺就的牌桌' },
  { id: 'table_starry', category: 'table', name: '星穹神殿', icon: '✨', desc: '星河流转、符文法阵托起的圣殿' },
  { id: 'bubble_line_dog', category: 'bubble', name: '线条小狗', icon: '🐶', desc: '手绘黑白线条与小狗耳朵' },
  { id: 'bubble_cat', category: 'bubble', name: '软萌猫猫', icon: '🐱', desc: '奶油猫耳与胡须小气泡' },
  { id: 'bubble_vampire', category: 'bubble', name: '暗夜吸血鬼', icon: '🧛', desc: '猩红披风与尖牙暗纹' },
  { id: 'bubble_bat', category: 'bubble', name: '蝙蝠伯爵', icon: '🦇', desc: '紫黑哥特与蝙蝠剪影' },
  { id: 'bubble_ghost', category: 'bubble', name: '幽灵夜话', icon: '👻', desc: '半透明幽蓝与幽灵尾巴' },
  { id: 'bubble_star', category: 'bubble', name: '星愿信笺', icon: '✨', desc: '星尘渐变与流光描边' },
]

export const COSMETIC_MAP = Object.fromEntries(COSMETIC_ITEMS.map((c) => [c.id, c]))
export const CATEGORY_MAP = Object.fromEntries(COSMETIC_CATEGORIES.map((c) => [c.id, c]))

export function cosmeticInfo(id, category) {
  if (!id || id === 'default') {
    const cat = CATEGORY_MAP[category]
    return {
      id: 'default', category: category || '', name: cat?.default_name || '经典样式',
      icon: cat?.icon || '✨', desc: '默认自带样式',
    }
  }
  return COSMETIC_MAP[id] || { id, category: category || '', name: id, icon: '✨', desc: '' }
}

export function itemsByCategory(category) {
  return COSMETIC_ITEMS.filter((c) => c.category === category)
}

// 牌桌背景 id → 主题样式类名（default → table-theme-default；table_sakura → table-theme-sakura）
export function tableThemeClass(id) {
  const key = id && id !== 'default' ? String(id).replace(/^table_/, '') : 'default'
  return `table-theme-${key}`
}
