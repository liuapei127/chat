<script setup>
defineProps({ kind: { default: 'leaf' }, name: { default: '' }, size: { default: 48 } })
const colors = { leaf: ['#d8e7d8', '#47654b'], sun: ['#f7e8c4', '#a8773e'], moon: ['#e1def0', '#797091'], sea: ['#d9e9ec', '#517d89'], peach: ['#f2deda', '#ae7266'], ink: ['#dde2e3', '#5a6f71'] }
</script>
<template>
  <div class="avatar" :style="{ width: size + 'px', height: size + 'px', background: (colors[kind] || colors.leaf)[0], color: (colors[kind] || colors.leaf)[1] }" :aria-label="name">
    <svg v-if="kind === 'leaf'" viewBox="0 0 64 64" fill="none"><path d="M32 52V30M32 39C15 40 13 28 14 23c12-1 21 5 18 16ZM32 32c-3-13 5-20 17-20 0 12-6 21-17 20Z" fill="currentColor" opacity=".8"/><path d="M22 53h20" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>
    <svg v-else-if="kind === 'sun'" viewBox="0 0 64 64" fill="none"><g fill="currentColor" opacity=".72"><ellipse cx="32" cy="19" rx="7" ry="12"/><ellipse cx="32" cy="45" rx="7" ry="12"/><ellipse cx="19" cy="32" rx="12" ry="7"/><ellipse cx="45" cy="32" rx="12" ry="7"/></g><circle cx="32" cy="32" r="11" fill="#ffefc9"/><circle cx="29" cy="31" r="1.4" fill="currentColor"/><circle cx="36" cy="31" r="1.4" fill="currentColor"/><path d="M29 36q3 3 7 0" stroke="currentColor" stroke-width="1.5"/></svg>
    <svg v-else-if="kind === 'moon'" viewBox="0 0 64 64"><path d="M43 13A23 23 0 1 0 52 44 24 24 0 0 1 43 13Z" fill="currentColor" opacity=".7"/><circle cx="47" cy="20" r="2" fill="currentColor"/><path d="m50 31 2-3 2 3-2 3Z" fill="currentColor"/></svg>
    <svg v-else-if="kind === 'sea'" viewBox="0 0 64 64" fill="none"><path d="M7 38c10-3 13-17 26-17 11 0 16 10 15 16l9-8c1 18-15 24-29 20C17 47 12 41 7 38Z" fill="currentColor" opacity=".75"/><circle cx="25" cy="30" r="2" fill="#fff"/><path d="M31 14V8M35 16l4-5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
    <svg v-else-if="kind === 'peach'" viewBox="0 0 64 64" fill="none"><path d="M32 23c-23-11-32 19-13 29 7 4 11 1 13-1 4 3 9 4 15 0 17-12 8-38-15-28Z" fill="currentColor" opacity=".65"/><path d="M32 26c-3 10-2 18 0 25M32 22c-2-11 8-16 17-13-1 10-10 15-17 13Z" stroke="currentColor" stroke-width="2.5"/></svg>
    <span v-else>{{ name.slice(0, 1) || '青' }}</span>
  </div>
</template>
