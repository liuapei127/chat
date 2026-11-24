<script setup>
defineProps({ name: String, size: { default: 22 } })
const paths = {
  chat: 'M20 11.5a8 8 0 0 1-8 8H6l-4 2 1.6-5A8 8 0 1 1 20 11.5Z M7 10h.01M11 10h.01M15 10h.01',
  people: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75',
  user: 'M20 21v-2a7 7 0 0 0-14 0v2 M13 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8',
  plus: 'M12 5v14 M5 12h14', search: 'M21 21l-4.5-4.5 M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15',
  back: 'M15 18l-6-6 6-6', close: 'M6 6l12 12 M18 6 6 18',
  settings: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2',
  leaf: 'M20 3C7 2 2 8 5 15c4 7 15 4 15-12Z M5 20 16 8',
  memory: 'M9 3a3 3 0 0 0-5 2 3 3 0 0 0-2 5 3 3 0 0 0 1 6 3 3 0 0 0 6 3V3Z M15 3a3 3 0 0 1 5 2 3 3 0 0 1 2 5 3 3 0 0 1-1 6 3 3 0 0 1-6 3V3Z M5 9h4 M15 9h4 M6 15h3 M15 15h3',
  doc: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6Z M14 2v6h6 M8 13h8 M8 17h6',
  edit: 'M12 20H4V12 M16 3l5 5L10 19l-6 1 1-6L16 3Z M13 6l5 5',
  more: 'M5 12h.01 M12 12h.01 M19 12h.01',
  check: 'M5 12l4 4L19 6', chevron: 'M9 5l7 7-7 7',
  logout: 'M9 3H4v18h5 M14 8l5 4-5 4 M8 12h11',
  download: 'M12 3v12 M7 10l5 5 5-5 M4 16v5h16v-5',
  trash: 'M3 6h18 M9 6V3h6v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7',
  lock: 'M5 10h14v11H5V10Z M8 10V6a4 4 0 0 1 8 0v4 M12 14v3',
  globe: 'M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0 M3 12h18 M12 3c5 5 5 13 0 18-5-5-5-13 0-18',
  info: 'M12 11v6 M12 7h.01 M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0',
  key: 'M14 3a7 7 0 0 0-6 10L2 19v3h4v-3h3l3-3A7 7 0 1 0 14 3 M16 7h.01',
  sun: 'M12 3V1 M12 23v-2 M1 12h2 M21 12h2 M4 4l2 2 M18 18l2 2 M4 20l2-2 M18 6l2-2 M17 12a5 5 0 1 0-10 0 5 5 0 0 0 10 0',
  stop: 'M6 6h12v12H6Z', copy: 'M9 9h12v12H9Z M15 5V2H2v13h3',
}
</script>
<template><svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name] || paths.chat" /></svg></template>
