<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import Icon from './components/Icon.vue'
import Avatar from './components/Avatar.vue'

const user = ref(null), booting = ref(true), authMode = ref('login'), authBusy = ref(false)
const auth = ref({ username: '', password: '', nickname: '', invite: '' }), authError = ref(''), inviteRequired = ref(false)
const chars = ref([]), selectedId = ref(''), messages = ref([]), loadingMessages = ref(false), hasMore = ref(false)
const filter = ref(''), section = ref('messages'), mobileChat = ref(false), draft = ref(''), sending = ref(false)
const messageList = ref(null), inputEl = ref(null), toast = ref(''), panel = ref(''), modal = ref(''), modalBusy = ref(false)
const characterForm = ref({}), editId = ref(''), formTab = ref('character'), memories = ref([]), docs = ref([])
const memoryDraft = ref(''), editingMemory = ref(''), profile = ref({}), usage = ref(null), requestError = ref('')
const contextEngine = ref(''), panelLoading = ref(false), menuOpen = ref(false), uploadInput = ref(null)
const confirmBox = ref(null), installEvent = ref(null), isInstalled = ref(false)
let controller = null, toastTimer, messagesRequest = 0, refreshTimer
const selected = computed(() => chars.value.find(c => c.id === selectedId.value))
const shownChars = computed(() => chars.value.filter(c => (c.name + c.remark + c.last_message).toLowerCase().includes(filter.value.toLowerCase())))
const configured = computed(() => user.value?.has_api_key || user.value?.server_configured)
const totalInput = computed(() => usage.value?.breakdown.reduce((n, r) => n + r.prompt, 0) || 0)
const totalOutput = computed(() => usage.value?.breakdown.reduce((n, r) => n + r.completion, 0) || 0)
const avatars = ['leaf', 'sun', 'moon', 'sea', 'peach', 'ink']

function notify(text) { toast.value = text; clearTimeout(toastTimer); toastTimer = setTimeout(() => toast.value = '', 3500) }
function errorText(data) {
  if (Array.isArray(data.detail)) return data.detail.map(e => ({ username: '用户名为 3–32 位字母、数字或下划线', password: '密码需要 8–128 个字符', name: '请填写角色名字' }[e.loc?.at(-1)] || '请检查填写内容')).join('；')
  return data.detail || '请求没有完成，请稍后重试'
}
async function api(path, options = {}) {
  const headers = options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }
  const response = await fetch('/api' + path, { ...options, credentials: 'same-origin', headers: { ...headers, ...options.headers } })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith('/auth/')) { user.value = null; modal.value = ''; panel.value = '' }
    throw new Error(errorText(data))
  }
  return data
}
const post = (body) => ({ method: 'POST', body: JSON.stringify(body) })
function formatTime(ts) { if (!ts) return ''; const d = new Date(ts * 1000); return d.toDateString() === new Date().toDateString() ? d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' }) }
function longDate(ts) { return new Date(ts * 1000).toLocaleString('zh-CN', { month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' }) }
function count(n) { return new Intl.NumberFormat('zh-CN').format(n || 0) }
async function scrollBottom(force = true) { await nextTick(); const el = messageList.value; if (el && (force || el.scrollHeight - el.scrollTop - el.clientHeight < 180)) el.scrollTo({ top: el.scrollHeight, behavior: sending.value ? 'auto' : 'smooth' }) }
async function loadChars() { chars.value = await api('/characters'); if (!selectedId.value && chars.value.length) await choose(chars.value[0], false) }
async function choose(c, open = true) {
  if (sending.value && c.id !== selectedId.value) return notify('等这条回复完成后再切换，或先停止回复')
  selectedId.value = c.id; mobileChat.value = open; section.value = 'messages'; requestError.value = ''; menuOpen.value = false; draft.value = ''; contextEngine.value = ''
  panel.value = ''; loadingMessages.value = true
  const id = ++messagesRequest
  try { const data = await api(`/characters/${c.id}/messages`); if (id === messagesRequest) { messages.value = data.items; hasMore.value = data.has_more; await scrollBottom() } }
  catch (e) { notify(e.message) } finally { if (id === messagesRequest) loadingMessages.value = false }
}
async function olderMessages() {
  if (loadingMessages.value || !hasMore.value) return
  loadingMessages.value = true
  const cid = selectedId.value, el = messageList.value, height = el?.scrollHeight || 0
  try { const data = await api(`/characters/${cid}/messages?before=${messages.value[0].created}`); if (cid === selectedId.value) { messages.value = [...data.items, ...messages.value]; hasMore.value = data.has_more; await nextTick(); if (el) el.scrollTop += el.scrollHeight - height } } catch (e) { notify(e.message) } finally { loadingMessages.value = false }
}
async function authenticate() {
  authBusy.value = true; authError.value = ''
  try { user.value = await api('/auth/' + (authMode.value === 'login' ? 'login' : 'register'), post(auth.value)); auth.value.password = ''; await loadChars(); if (authMode.value === 'register' && !configured.value) notify('账号创建好了。到「我的」配置模型后，就可以开始聊天。') }
  catch (e) { authError.value = e.message } finally { authBusy.value = false }
}
async function logout() {
  if (sending.value) return notify('请先停止当前回复')
  try { await api('/auth/logout', post({})); user.value = null; chars.value = []; selectedId.value = ''; messages.value = []; modal.value = ''; panel.value = ''; section.value = 'messages'; mobileChat.value = false }
  catch (e) { notify(e.message) }
}
async function send() {
  const text = draft.value.trim()
  if (!text || sending.value || !selected.value) return
  if (!configured.value) { openProfile(); return notify('先配置一个聊天模型吧') }
  const cid = selectedId.value
  sending.value = true; requestError.value = ''; draft.value = ''; controller = new AbortController()
  let current = null, accepted = false, finished = false, streamFailed = false
  try {
    const response = await fetch(`/api/characters/${cid}/chat`, { ...post({ content: text }), headers: { 'Content-Type': 'application/json' }, signal: controller.signal, credentials: 'same-origin' })
    if (!response.ok) { const error = await response.json(); throw new Error(errorText(error)) }
    const reader = response.body.getReader(), decoder = new TextDecoder()
    let buffer = ''
    async function receive(line) {
      if (!line.trim()) return
      const e = JSON.parse(line)
      if (e.type === 'start') {
        accepted = true
        messages.value.push({ id: e.user_id, role: 'user', content: text, status: 'pending', created: Date.now() / 1000 })
        messages.value.push({ id: e.assistant_id, role: 'assistant', content: '', status: 'streaming', created: Date.now() / 1000 })
        current = messages.value.at(-1); await scrollBottom()
      } else if (e.type === 'delta' && current) { current.content += e.content; await scrollBottom(false) }
      else if (e.type === 'context') { contextEngine.value = e.engine; if (e.warning) notify(e.warning) }
      else if (e.type === 'error') { streamFailed = true; requestError.value = e.message; if (current) current.status = 'failed' }
      else if (e.type === 'done') { finished = true; if (current) { current.status = 'done'; current.prompt_tokens = e.usage?.prompt; current.completion_tokens = e.usage?.completion } }
    }
    while (true) { const { value, done } = await reader.read(); buffer += decoder.decode(value || new Uint8Array(), { stream: !done }); const lines = buffer.split('\n'); buffer = lines.pop(); for (const line of lines) await receive(line); if (done) { if (buffer.trim()) await receive(buffer); break } }
    if (!finished && !streamFailed) requestError.value = '连接中断，已收到的内容已保留。你可以继续发送消息。'
  } catch (e) {
    if (e.name === 'AbortError') { if (current) current.status = 'interrupted'; notify('已停止回复') }
    else { requestError.value = e.message; if (!accepted) draft.value = text }
  } finally {
    if (current?.status === 'streaming') current.status = 'interrupted'
    sending.value = false; controller = null
    if (finished) { const previous = messages.value.at(-2); if (previous) previous.status = 'done' }
    try { await loadChars() } catch { /* Chat remains usable when list refresh fails. */ }
    if (selected.value?.split_bubbles) await scrollBottom(false)
  }
}
function keydown(e) { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && window.matchMedia('(min-width: 769px)').matches) { e.preventDefault(); send() } }
function resizeInput() { if (inputEl.value) { inputEl.value.style.height = 'auto'; inputEl.value.style.height = Math.min(inputEl.value.scrollHeight, 132) + 'px' } }
watch(draft, () => nextTick(resizeInput))
function newCharacter() {
  editId.value = ''; characterForm.value = { name: '', remark: '', avatar: 'leaf', background: '', personality: '', style: '像微信里的朋友一样，自然、简短，不长篇说教。', greeting: '你好，今天有什么想和我聊的？', boundaries: '尊重对方的现实生活；被问到身份时诚实说明是 AI 角色。', user_persona: '', memory: true, split_bubbles: true, search: false }
  formTab.value = 'character'; modal.value = 'character'
}
function editCharacter() { if (!selected.value) return; editId.value = selectedId.value; characterForm.value = { ...selected.value }; formTab.value = 'character'; modal.value = 'character'; menuOpen.value = false }
async function saveCharacter() {
  modalBusy.value = true
  try { const data = await api('/characters' + (editId.value ? '/' + editId.value : ''), { method: editId.value ? 'PUT' : 'POST', body: JSON.stringify(characterForm.value) }); modal.value = ''; await loadChars(); await choose(data); notify(editId.value ? '角色设定已保存，下次回复生效' : '新的朋友已经加入了') }
  catch (e) { notify(e.message) } finally { modalBusy.value = false }
}
async function openPanel(type) {
  if (!selected.value) return
  panel.value = panel.value === type ? '' : type; menuOpen.value = false
  if (!panel.value) return
  panelLoading.value = true
  const cid = selectedId.value
  try { const [m, d] = await Promise.all([api(`/characters/${cid}/memories`), api(`/characters/${cid}/documents`)]); if (cid === selectedId.value) { memories.value = m; docs.value = d } }
  catch (e) { notify(e.message) } finally { panelLoading.value = false }
}
async function saveMemory() {
  if (!memoryDraft.value.trim()) return
  modalBusy.value = true
  try { await api(`/characters/${selectedId.value}/memories` + (editingMemory.value ? '/' + editingMemory.value : ''), { method: editingMemory.value ? 'PUT' : 'POST', body: JSON.stringify({ content: memoryDraft.value }) }); memories.value = await api(`/characters/${selectedId.value}/memories`); memoryDraft.value = ''; editingMemory.value = ''; notify('记忆已保存') }
  catch (e) { notify(e.message) } finally { modalBusy.value = false }
}
function askConfirm(title, text, action, danger = true) { confirmBox.value = { title, text, action, danger } }
async function confirmAction() {
  modalBusy.value = true
  try { await confirmBox.value.action(); confirmBox.value = null }
  catch (e) { notify(e.message) } finally { modalBusy.value = false }
}
function deleteMemory(m) { askConfirm('忘记这条记忆？', '删除后，它不会再作为今后聊天的参考。', async () => { await api(`/characters/${selectedId.value}/memories/${m.id}`, { method: 'DELETE' }); memories.value = memories.value.filter(x => x.id !== m.id) }) }
async function uploadDocument(e) {
  const file = e.target.files[0]; if (!file) return
  if (file.size > 1048576) { e.target.value = ''; return notify('请选择 1 MB 以内的文件') }
  const data = new FormData(); data.append('file', file); panelLoading.value = true
  try { await api(`/characters/${selectedId.value}/documents`, { method: 'POST', body: data }); docs.value = await api(`/characters/${selectedId.value}/documents`); notify('设定文档已保存，聊天时会按需参考') }
  catch (e) { notify(e.message) } finally { panelLoading.value = false; e.target.value = '' }
}
function removeDocument(doc) { askConfirm('移除这份设定？', doc.name, async () => { await api(`/characters/${selectedId.value}/documents/${doc.id}`, { method: 'DELETE' }); docs.value = docs.value.filter(x => x.id !== doc.id) }) }
function clearHistory() { menuOpen.value = false; askConfirm('清空聊天记录？', '这个角色的消息会被删除。角色设定和长期记忆会保留。建议先导出备份。', async () => { await api(`/characters/${selectedId.value}/messages`, { method: 'DELETE' }); messages.value = []; hasMore.value = false; await loadChars(); notify('聊天记录已清空') }) }
function removeCharacter() { askConfirm('删除这个角色？', '角色、聊天记录、长期记忆和设定文档会一起删除，无法撤销。', async () => { await api(`/characters/${selectedId.value}`, { method: 'DELETE' }); selectedId.value = ''; messages.value = []; modal.value = ''; panel.value = ''; mobileChat.value = false; await loadChars(); notify('角色已删除') }) }
async function exportChat() {
  menuOpen.value = false
  try { const data = await api(`/characters/${selectedId.value}/export`); const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })); const a = document.createElement('a'); a.href = url; a.download = `青聊-${selected.value.name}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); notify('备份已导出') }
  catch (e) { notify(e.message) }
}
function openProfile() { profile.value = { nickname: user.value.nickname, persona: user.value.persona, base_url: user.value.base_url, model: user.value.model, api_key: '', clear_api_key: false }; modal.value = 'profile'; menuOpen.value = false }
async function saveProfile() {
  modalBusy.value = true
  try { user.value = await api('/me', { method: 'PUT', body: JSON.stringify({ ...profile.value, base_url: profile.value.clear_api_key ? '' : profile.value.base_url }) }); profile.value.api_key = ''; modal.value = ''; notify('个人设置已保存') }
  catch (e) { notify(e.message) } finally { modalBusy.value = false }
}
async function openSection(name) {
  section.value = name; mobileChat.value = false
  if (name === 'me') { try { usage.value = await api('/usage') } catch (e) { notify(e.message) } }
}
async function copyMessage(text) {
  try { await navigator.clipboard.writeText(text); notify('已复制') } catch { notify('当前浏览器不支持快捷复制，可以长按文字选择') }
}
function paragraphs(m) { return selected.value?.split_bubbles && m.role === 'assistant' && m.status !== 'streaming' ? m.content.split(/\n\s*\n/).filter(Boolean) : [m.content] }
async function install() { if (installEvent.value) { await installEvent.value.prompt(); installEvent.value = null } else notify('在手机浏览器菜单中选择「添加到桌面」。不同系统提供的安装方式可能不同。') }
function handleInstall(e) { e.preventDefault(); installEvent.value = e }
function handleEscape(e) { if (e.key === 'Escape') { if (confirmBox.value) confirmBox.value = null; else if (!modalBusy.value) { modal.value = ''; panel.value = ''; menuOpen.value = false } } }
function focusDialog() { nextTick(() => { document.querySelector('.modal input, .modal button')?.focus() }) }
watch(modal, focusDialog)
function trapFocus(e) {
  if (e.key !== 'Tab') return
  const nodes = [...e.currentTarget.querySelectorAll('button:not(:disabled),input:not(:disabled),textarea:not(:disabled),select,a[href]')].filter(el => el.offsetParent !== null)
  const first = nodes[0], last = nodes.at(-1)
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus() }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus() }
}
onMounted(async () => {
  window.addEventListener('beforeinstallprompt', handleInstall); window.addEventListener('keydown', handleEscape)
  isInstalled.value = window.matchMedia('(display-mode: standalone)').matches
  try { const c = await api('/config'); inviteRequired.value = c.invite_required; const response = await fetch('/api/me', { credentials: 'same-origin' }); if (response.ok) { user.value = await response.json(); await loadChars() } }
  catch { authError.value = '暂时连接不到服务，请刷新重试。' } finally { booting.value = false }
  refreshTimer = setInterval(async () => { if (!user.value || sending.value || !panel.value || document.hidden) return; try { memories.value = await api(`/characters/${selectedId.value}/memories`) } catch { /* Explicit actions show errors. */ } }, 20000)
})
onBeforeUnmount(() => { controller?.abort(); clearInterval(refreshTimer); clearTimeout(toastTimer); window.removeEventListener('beforeinstallprompt', handleInstall); window.removeEventListener('keydown', handleEscape) })
</script>

<template>
  <div v-if="booting" class="boot"><div class="brand-mark"><Icon name="chat" :size="30"/></div><p>青聊，马上就好</p></div>
  <main v-else-if="!user" class="auth-layout">
    <section class="auth-story">
      <a class="wordmark" href="/" aria-label="青聊首页"><span class="brand-mark"><Icon name="chat" :size="26"/></span><b>青聊</b><span class="wordmark-note">QINGLIAO</span></a>
      <div class="story-copy"><span class="eyebrow">一方属于你的聊天空间</span><h1>有话，<br/>慢慢说<span>。</span></h1><p>让日常的小事有个去处，<br/>让每一次对话，都有回响。</p></div>
      <div class="story-conversation" aria-hidden="true"><div class="story-message"><Avatar kind="leaf" :size="46"/><span>今天有什么开心的小事吗？</span></div><div class="story-message outgoing"><span>回家的路上，看到了一片很好看的云。</span><Avatar kind="sun" :size="42"/></div><div class="story-message"><Avatar kind="leaf" :size="46"/><span>那就把这朵云，存进今天的记忆里。</span></div><span class="story-label"><Icon name="leaf" :size="15"/> 一点陪伴，一点被记住</span></div>
      <div class="story-footer"><span>你的角色 · 你的记忆 · 你的节奏</span><span>AI 陪伴聊天</span></div>
    </section>
    <section class="auth-form-area"><div class="mobile-brand wordmark"><span class="brand-mark"><Icon name="chat"/></span><b>青聊</b></div>
      <form class="auth-form" @submit.prevent="authenticate"><span class="eyebrow">{{ authMode === 'login' ? '很高兴，又见到你' : '从一声你好开始' }}</span><h2>{{ authMode === 'login' ? '欢迎回来' : '创建你的青聊账号' }}</h2><p class="auth-caption">{{ authMode === 'login' ? '登录后，接着上一次的话题聊。' : '给自己留一个可以自在说话的地方。' }}</p>
        <div class="segmented"><button type="button" :class="{ active: authMode === 'login' }" @click="authMode = 'login'; authError = ''">登录</button><button type="button" :class="{ active: authMode === 'register' }" @click="authMode = 'register'; authError = ''">注册</button></div>
        <label>用户名<input v-model="auth.username" name="username" autocomplete="username" required minlength="3" maxlength="32" pattern="[a-zA-Z0-9_]+" placeholder="字母、数字或下划线" /></label>
        <label v-if="authMode === 'register'">怎么称呼你<input v-model="auth.nickname" name="nickname" autocomplete="nickname" maxlength="30" placeholder="朋友们熟悉的名字"/></label>
        <label>密码<input v-model="auth.password" name="password" type="password" :autocomplete="authMode === 'login' ? 'current-password' : 'new-password'" required minlength="8" maxlength="128" placeholder="至少 8 个字符"/></label>
        <label v-if="authMode === 'register' && inviteRequired">邀请码<input v-model="auth.invite" required maxlength="128" placeholder="输入朋友分享给你的邀请码"/></label>
        <p v-if="authError" class="error-line" role="alert"><Icon name="info" :size="17"/>{{ authError }}</p>
        <button class="primary auth-submit" :disabled="authBusy">{{ authBusy ? '稍等一下…' : authMode === 'login' ? '回到青聊' : '开始新的相遇' }}</button>
        <p class="auth-privacy"><Icon name="lock" :size="14"/>角色、消息与记忆保存在你的账号里</p><p class="ai-note">这里的聊天对象是 AI 角色。它会认真回应，也可能记错；重要的事，请以现实为准。</p>
      </form><span class="auth-footnote">每个平凡的日子，都值得被倾听。</span>
    </section>
  </main>

  <main v-else class="app-shell" :class="{ 'mobile-chat-open': mobileChat, 'section-me': section === 'me', 'section-people': section === 'people' }">
    <nav class="rail" aria-label="主导航"><a href="/" class="rail-logo" title="青聊"><Icon name="chat" :size="29"/></a><div class="rail-items"><button :class="{ active: section === 'messages' }" @click="openSection('messages')" title="消息" aria-label="消息"><Icon name="chat"/><span>消息</span></button><button :class="{ active: section === 'people' }" @click="openSection('people')" title="角色" aria-label="角色"><Icon name="people"/><span>角色</span></button></div><button class="rail-me" :class="{ active: section === 'me' }" @click="openSection('me')" aria-label="我的"><Avatar kind="ink" :name="user.nickname" :size="37"/><span>我的</span></button></nav>
    <aside class="conversation-sidebar" v-if="section !== 'me'"><header class="sidebar-header"><div><span class="eyebrow">留一点时间，给对话</span><h1>{{ section === 'people' ? '我的朋友' : '消息' }}<span class="small-count">{{ chars.length }}</span></h1></div><button class="icon-button add-button" @click="newCharacter" aria-label="添加角色" title="添加角色"><Icon name="plus"/></button></header><div class="search-field"><Icon name="search" :size="17"/><input v-model="filter" aria-label="搜索角色" placeholder="搜索名字或聊天内容"/><button v-if="filter" @click="filter = ''" aria-label="清空搜索"><Icon name="close" :size="15"/></button></div>
      <div class="conversation-items"><button v-for="c in shownChars" :key="c.id" class="conversation-item" :class="{ selected: selectedId === c.id }" @click="choose(c)"><Avatar :kind="c.avatar" :name="c.name" :size="48"/><div class="conversation-text"><div class="conversation-top"><b>{{ c.name }}</b><time>{{ formatTime(c.last_at) }}</time></div><p>{{ c.last_message || c.remark || '来聊聊今天吧' }}</p></div></button><div v-if="!shownChars.length" class="list-empty"><Icon name="people" :size="32"/><p>{{ filter ? '没有找到这个名字' : '期待认识新的朋友' }}</p><button v-if="!filter" class="text-button" @click="newCharacter">添加第一个角色</button></div></div>
      <div class="sidebar-bottom"><Icon name="leaf" :size="17"/><p>话不必很多，<br/>有人回应就很好。</p><span>青聊</span></div>
    </aside>

    <section v-if="section === 'me'" class="profile-page"><header><span class="eyebrow">照顾好自己，也照顾好对话</span><h1>我的</h1></header><div class="profile-hero"><Avatar kind="ink" :name="user.nickname" :size="76"/><div><h2>{{ user.nickname }}</h2><p>@{{ user.username }}</p></div><button class="secondary" @click="openProfile"><Icon name="edit" :size="17"/>编辑资料</button></div>
      <div class="usage-grid"><div><span>今日聊天</span><strong>{{ count(usage?.today_messages) }}<small v-if="usage?.daily_limit"> / {{ usage.daily_limit }}</small></strong><p>每天北京时间零点更新</p></div><div><span>今日 Token</span><strong>{{ count(usage?.today_tokens) }}</strong><p>包含聊天、记忆与向量化</p></div><div><span>累计 Token</span><strong>{{ count(usage?.total_tokens) }}</strong><p>输入 {{ count(totalInput) }} · 输出 {{ count(totalOutput) }}</p></div></div>
      <p class="usage-note">仅统计模型服务返回的实际用量；未返回用量或中途断开的请求可能未计入。不同模型的费用请以服务商账单为准。</p>
      <div class="settings-list"><button @click="openProfile"><span class="setting-symbol"><Icon name="key"/></span><span><b>模型与我的身份</b><small>{{ configured ? (user.model || user.default_model) + ' · 已配置' : '填写 API Key 后开始聊天' }}</small></span><Icon name="chevron" :size="17"/></button><button @click="install"><span class="setting-symbol"><Icon name="download"/></span><span><b>{{ isInstalled ? '已在独立窗口中使用' : '把青聊放到手机桌面' }}</b><small>手机浏览器中打开，随时回来聊</small></span><Icon name="chevron" :size="17"/></button><div class="setting-info"><span class="setting-symbol"><Icon name="memory"/></span><span><b>记忆检索</b><small>{{ user.memory_backend }} · 每 {{ user.memory_interval }} 轮起自动整理</small></span></div><button @click="askConfirm('退出登录？', '聊天记录和角色会保留在账号里。', logout, false)"><span class="setting-symbol"><Icon name="logout"/></span><span><b>退出登录</b><small>下次登录，继续上一次的话题</small></span><Icon name="chevron" :size="17"/></button></div><p class="profile-footer">青聊 QINGLIAO <span>·</span> 与 AI 角色自在交谈</p>
    </section>

    <section v-else class="chat-workspace">
      <template v-if="selected"><header class="chat-header"><button class="icon-button mobile-back" @click="mobileChat = false" aria-label="返回消息列表"><Icon name="back"/></button><Avatar class="mobile-chat-avatar" :kind="selected.avatar" :size="37"/><div class="chat-heading"><h2>{{ selected.name }}<span class="ai-tag">AI 角色</span></h2><p>{{ sending ? '正在输入…' : selected.remark || '有话，慢慢说' }}</p></div><div class="header-actions"><button class="icon-button memory-header" :class="{ active: panel === 'memory' }" @click="openPanel('memory')" aria-label="长期记忆" title="长期记忆"><Icon name="memory"/></button><button class="icon-button" @click="editCharacter" title="角色设定" aria-label="角色设定"><Icon name="settings"/></button><div class="menu-anchor"><button class="icon-button" @click="menuOpen = !menuOpen" aria-label="更多操作"><Icon name="more"/></button><div v-if="menuOpen" class="dropdown"><button @click="openPanel('documents')"><Icon name="doc" :size="17"/>设定文档</button><button @click="exportChat"><Icon name="download" :size="17"/>导出聊天备份</button><button class="danger" :disabled="sending" @click="clearHistory"><Icon name="trash" :size="17"/>清空聊天记录</button></div></div></div></header>
        <div v-if="!configured" class="setup-banner"><Icon name="key" :size="18"/><span>你的聊天空间准备好了，还差一个模型。</span><button @click="openProfile">去配置</button></div>
        <div class="messages-area" ref="messageList" aria-live="polite" aria-relevant="additions text" :aria-busy="loadingMessages"><button v-if="hasMore" class="older-button" :disabled="loadingMessages" @click="olderMessages">{{ loadingMessages ? '正在加载…' : '查看更早的消息' }}</button><div class="chat-date">{{ messages.length ? longDate(messages[0].created) : '新的话题，从这里开始' }}</div>
          <div class="beginning"><span class="beginning-line"></span><Icon name="leaf" :size="15"/><span>有些话，想到就说</span><span class="beginning-line"></span></div>
          <div v-if="loadingMessages && !messages.length" class="loading-messages">正在找回你们的对话…</div>
          <article v-for="m in messages" :key="m.id" class="message-row" :class="[m.role, { 'message-interrupted': ['failed', 'interrupted'].includes(m.status) }]">
            <Avatar :kind="m.role === 'user' ? 'ink' : selected.avatar" :name="m.role === 'user' ? user.nickname : selected.name" :size="38"/>
            <div class="message-body"><span class="sender-name">{{ m.role === 'user' ? user.nickname : selected.name }}</span><div class="bubbles"><div v-for="(part, index) in paragraphs(m)" :key="index" class="bubble"><span v-if="part">{{ part }}</span><span v-else-if="m.status === 'streaming'" class="typing"><i></i><i></i><i></i></span><span v-else class="empty-response">{{ m.status === 'done' ? '空消息' : '回复未完成' }}</span><span v-if="m.status === 'streaming' && part" class="typing-caret"></span></div></div><div class="message-meta"><span v-if="m.status === 'failed'">回复失败</span><span v-else-if="m.status === 'interrupted'">已停止或中断</span><time v-else>{{ formatTime(m.created) }}</time><button v-if="m.content" @click="copyMessage(m.content)" aria-label="复制消息" title="复制"><Icon name="copy" :size="13"/></button></div></div>
          </article><div v-if="!messages.length && !loadingMessages" class="chat-empty"><Avatar :kind="selected.avatar" :size="86"/><h3>和{{ selected.name }}打个招呼吧</h3><p>{{ selected.greeting || '分享一点今天的小事，或者就说一声你好。' }}</p></div>
        </div>
        <div class="composer-area"><div v-if="requestError" class="request-error" role="alert"><Icon name="info" :size="16"/><span>{{ requestError }}</span><button @click="requestError = ''" aria-label="关闭错误提示"><Icon name="close" :size="15"/></button></div><div class="composer-tools"><button @click="openPanel('memory')" :class="{ enabled: selected.memory }"><Icon name="memory" :size="16"/>{{ selected.memory ? '记忆已开启' : '记忆已关闭' }}</button><button @click="openPanel('documents')"><Icon name="doc" :size="16"/>设定文档</button><button v-if="selected.search" class="enabled" @click="editCharacter"><Icon name="globe" :size="16"/>联网已开启</button><span class="context-engine" v-if="contextEngine">{{ contextEngine }}</span></div><form class="composer" @submit.prevent="send"><textarea ref="inputEl" v-model="draft" maxlength="4000" rows="2" :placeholder="`给${selected.name}发消息…`" aria-label="聊天消息" @keydown="keydown" :disabled="sending"/><div class="composer-bottom"><span class="keyboard-hint">Enter 发送 · Shift + Enter 换行</span><span class="mobile-hint">想到什么，都可以说说</span><span v-if="draft.length > 3000" class="length-hint">{{ draft.length }}/4000</span><button v-if="sending" type="button" class="stop-button" @click="controller?.abort()"><Icon name="stop" :size="14"/>停止回复</button><button v-else class="send-button" :disabled="!draft.trim()">发送</button></div></form><p class="composer-disclaimer">AI 角色的回答可能不准确，重要的事请认真核实。</p></div>
      </template>
      <div v-else class="workspace-empty"><div class="empty-illustration"><Icon name="chat" :size="62"/><span><Icon name="leaf" :size="26"/></span></div><span class="eyebrow">遇见新的对话</span><h2>有话，慢慢说。</h2><p>创建一个属于你的 AI 角色，<br/>从今天的小事开始聊起。</p><button class="primary" @click="newCharacter"><Icon name="plus" :size="18"/>添加一个朋友</button></div>
    </section>

    <div v-if="panel" class="panel-backdrop" @click="panel = ''"></div><aside v-if="panel && selected" class="detail-panel"><header><div><span class="eyebrow">关于{{ selected.name }}，关于你</span><h2>{{ panel === 'memory' ? '被记住的小事' : '故事的背景' }}</h2></div><button class="icon-button" @click="panel = ''" aria-label="关闭详情"><Icon name="close" :size="20"/></button></header><div class="panel-tabs"><button :class="{ active: panel === 'memory' }" @click="panel = 'memory'">长期记忆 <span>{{ memories.length }}</span></button><button :class="{ active: panel === 'documents' }" @click="panel = 'documents'">设定文档 <span>{{ docs.length }}</span></button></div>
      <div class="panel-content" v-if="panel === 'memory'"><p class="panel-intro">那些你希望被记住的偏好、约定和日常。记错了也没关系，随时可以修改。</p><div v-if="selected.memory_error" class="small-warning">{{ selected.memory_error }}</div><div v-if="!selected.memory" class="small-warning">当前角色已关闭记忆。保存的内容仍在，重新开启后会用于聊天。</div><form class="memory-editor" @submit.prevent="saveMemory"><textarea v-model="memoryDraft" rows="3" maxlength="500" aria-label="记忆内容" placeholder="例如：我喜欢雨天，不喜欢太甜的咖啡。"/><div><button v-if="editingMemory" type="button" class="text-button" @click="editingMemory = ''; memoryDraft = ''">取消编辑</button><button class="primary small" :disabled="!memoryDraft.trim() || modalBusy"><Icon name="plus" :size="15"/>{{ editingMemory ? '保存修改' : '记住这件事' }}</button></div></form><p v-if="panelLoading" class="muted">正在加载…</p><article class="memory-card" v-for="m in memories" :key="m.id"><div><span>{{ m.category }}</span><time>{{ formatTime(m.created) }}</time></div><p>{{ m.content }}</p><footer><button @click="editingMemory = m.id; memoryDraft = m.content" aria-label="编辑记忆"><Icon name="edit" :size="15"/>修改</button><button @click="deleteMemory(m)" aria-label="删除记忆"><Icon name="trash" :size="15"/>忘记</button></footer></article><div v-if="!memories.length && !panelLoading" class="panel-empty"><Icon name="leaf" :size="36"/><p>记忆会在相处中慢慢长出来</p><small>可以先手动添加，也可以聊几轮后<br/>让角色自动整理值得记住的小事。</small></div></div>
      <div class="panel-content" v-else><p class="panel-intro">上传角色的世界观、背景故事或关系设定。聊天时，会参考相关内容。</p><input ref="uploadInput" type="file" accept=".txt,.md" class="visually-hidden" @change="uploadDocument"/><button class="upload-zone" @click="uploadInput.click()" :disabled="panelLoading"><Icon name="doc" :size="29"/><b>{{ panelLoading ? '正在处理…' : '添加一份设定文档' }}</b><span>TXT / Markdown · UTF-8 · 每份不超过 1 MB</span></button><article v-for="d in docs" :key="d.id" class="document-card"><Icon name="doc" :size="24"/><div><b>{{ d.name }}</b><small>{{ d.chunks }} 个片段 · {{ formatTime(d.created) }}</small></div><button class="icon-button" @click="removeDocument(d)" aria-label="移除文档"><Icon name="trash" :size="16"/></button></article><p class="document-note">每个角色最多 5 份文档。文件内容只用于这个角色，其他账号无法读取。</p></div><div class="panel-footer"><Icon name="lock" :size="14"/>记忆按账号和角色分别保存</div>
    </aside>
    <nav class="mobile-nav" aria-label="手机导航"><button :class="{ active: section === 'messages' }" @click="openSection('messages')"><Icon name="chat"/><span>消息</span></button><button :class="{ active: section === 'people' }" @click="openSection('people')"><Icon name="people"/><span>角色</span></button><button :class="{ active: section === 'me' }" @click="openSection('me')"><Icon name="user"/><span>我的</span></button></nav>
  </main>

  <Teleport to="body"><div v-if="modal" class="modal-backdrop" @click.self="!modalBusy && (modal = '')"><section class="modal" role="dialog" aria-modal="true" :aria-label="modal === 'character' ? '角色设定' : '个人与模型设置'" @keydown="trapFocus"><header class="modal-header"><div><span class="eyebrow">{{ modal === 'character' ? '每一位朋友，都独一无二' : '让聊天更合你的心意' }}</span><h2>{{ modal === 'character' ? (editId ? '角色设定' : '认识一位新朋友') : '个人与模型设置' }}</h2></div><button class="icon-button" :disabled="modalBusy" @click="modal = ''" aria-label="关闭弹窗"><Icon name="close"/></button></header>
      <form v-if="modal === 'character'" @submit.prevent="saveCharacter" class="modal-form"><div class="modal-tabs"><button type="button" :class="{ active: formTab === 'character' }" @click="formTab = 'character'">TA 的设定</button><button type="button" :class="{ active: formTab === 'persona' }" @click="formTab = 'persona'">我的身份与偏好</button></div><div class="modal-scroll"><template v-if="formTab === 'character'"><div class="avatar-picker"><Avatar :kind="characterForm.avatar" :name="characterForm.name" :size="68"/><div><span>选择一个头像</span><div><button v-for="a in avatars" :key="a" type="button" :class="{ chosen: characterForm.avatar === a }" @click="characterForm.avatar = a" :aria-label="'选择' + a + '头像'"><Avatar :kind="a" :name="characterForm.name" :size="34"/></button></div></div></div><div class="form-two"><label>名字 <span class="required">*</span><input v-model="characterForm.name" required maxlength="30" placeholder="例如：林晚"/></label><label>一句话备注<input v-model="characterForm.remark" maxlength="80" placeholder="例如：在海边画画的老朋友"/></label></div><label>身份与背景<textarea v-model="characterForm.background" rows="3" maxlength="2500" placeholder="TA 在哪里生活，做什么工作，有什么故事？"/></label><label>性格<textarea v-model="characterForm.personality" rows="2" maxlength="1200" placeholder="温柔、坦率、幽默，或者有一点小傲娇…"/></label><label>说话风格<textarea v-model="characterForm.style" rows="2" maxlength="1200"/></label><label>初次见面的开场白<textarea v-model="characterForm.greeting" rows="2" maxlength="1000"/><small>创建时作为第一条消息；修改不会覆盖已有消息。</small></label><label>相处边界<textarea v-model="characterForm.boundaries" rows="2" maxlength="1200"/></label></template><template v-else><div class="form-note"><Icon name="user" :size="20"/><p>你可以在不同的故事里，拥有不同的身份。这里的设定只对当前角色生效。</p></div><label>在 TA 面前，我是…<textarea v-model="characterForm.user_persona" rows="5" maxlength="1500" placeholder="你希望 TA 如何称呼你？你们是什么关系？有哪些共同的故事？"/></label><div class="toggle-row"><span><b>长期记忆</b><small>定期整理对话中的事实和偏好，供以后聊天参考</small></span><input type="checkbox" class="switch" v-model="characterForm.memory" aria-label="开启长期记忆"/></div><div class="toggle-row"><span><b>分段聊天气泡</b><small>把分段回复显示成几条微信式短消息</small></span><input type="checkbox" class="switch" v-model="characterForm.split_bubbles" aria-label="开启分段气泡"/></div><div class="toggle-row"><span><b>联网搜索</b><small>支持百炼的联网能力，可能产生额外费用</small></span><input type="checkbox" class="switch" v-model="characterForm.search" aria-label="开启联网搜索"/></div></template></div><footer class="modal-footer"><button v-if="editId" type="button" class="text-button danger" :disabled="sending || modalBusy" @click="removeCharacter">删除角色</button><span v-else class="modal-footer-note">设定可以随时修改</span><button class="primary" :disabled="modalBusy || sending">{{ modalBusy ? '正在保存…' : editId ? '保存设定' : '开始认识 TA' }}</button></footer></form>
      <form v-else @submit.prevent="saveProfile" class="modal-form"><div class="modal-scroll"><div class="form-section-heading"><Icon name="user" :size="19"/><h3>关于我</h3></div><label>昵称<input v-model="profile.nickname" required maxlength="30"/></label><label>我的身份与偏好<textarea v-model="profile.persona" rows="3" maxlength="1500" placeholder="你喜欢的称呼、生活习惯，以及希望对方知道的事…"/><small>作为全局资料，所有角色都会参考。</small></label><div class="form-section-heading"><Icon name="key" :size="19"/><h3>模型设置</h3><span>{{ configured ? '已配置' : '待配置' }}</span></div><p class="form-help">支持百炼和 OpenAI 兼容接口。填写自己的 Key 后，聊天与记忆调用使用你的额度。</p><label>API Key<input v-model="profile.api_key" type="password" autocomplete="off" maxlength="512" :placeholder="user.has_api_key ? '已安全保存，留空保留原 Key' : user.server_configured ? '可留空，使用服务器模型' : '填写你的 API Key'"/><small>在服务端加密保存，保存后不会回传原文。</small></label><label v-if="user.has_api_key" class="checkbox-label"><input type="checkbox" v-model="profile.clear_api_key"/>移除已保存的个人 Key（同时清空自定义地址）</label><label>API 地址<input v-model="profile.base_url" type="url" :placeholder="user.default_base_url" maxlength="300" :disabled="profile.clear_api_key"/><small>通常以 /v1 结尾。留空使用服务器默认地址。</small></label><label>模型名称<input v-model="profile.model" :placeholder="user.default_model" maxlength="100"/><small>请填写服务商账户中可用的模型名称。</small></label><div class="form-note"><Icon name="leaf" :size="20"/><p>每轮只携带最近一段对话和少量相关记忆。自动记忆按多轮批量整理，联网默认关闭。</p></div></div><footer class="modal-footer"><span class="modal-footer-note"><Icon name="lock" :size="14"/>Key 只保存在服务端</span><button class="primary" :disabled="modalBusy">{{ modalBusy ? '正在保存…' : '保存设置' }}</button></footer></form>
    </section></div>
    <div v-if="confirmBox" class="confirm-backdrop" @click.self="!modalBusy && (confirmBox = null)"><section class="confirm-dialog" role="alertdialog" aria-modal="true" :aria-label="confirmBox.title" @keydown="trapFocus"><div class="confirm-symbol"><Icon :name="confirmBox.danger ? 'trash' : 'logout'" :size="26"/></div><h2>{{ confirmBox.title }}</h2><p>{{ confirmBox.text }}</p><div><button class="secondary" :disabled="modalBusy" @click="confirmBox = null">取消</button><button :class="confirmBox.danger ? 'danger-button' : 'primary'" :disabled="modalBusy" @click="confirmAction">{{ modalBusy ? '正在处理…' : '确认' }}</button></div></section></div>
    <Transition name="toast"><div v-if="toast" class="toast-message" role="status"><Icon name="info" :size="17"/>{{ toast }}</div></Transition>
  </Teleport>
</template>
