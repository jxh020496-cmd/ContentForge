import { reactive } from 'vue'

let seed = 0

export const messages = reactive([])

function close(id) {
  const index = messages.findIndex((item) => item.id === id)
  if (index >= 0) messages.splice(index, 1)
}

function open(options) {
  const item = {
    id: ++seed,
    type: options.type || 'info',
    text: String(options.text || ''),
    duration: Number(options.duration ?? 3000),
  }
  if (!item.text) return item.id

  messages.push(item)
  if (item.duration > 0) {
    window.setTimeout(() => close(item.id), item.duration)
  }
  return item.id
}

export const message = {
  open,
  close,
  info(text, options = {}) {
    return open({ ...options, text, type: 'info' })
  },
  success(text, options = {}) {
    return open({ ...options, text, type: 'success' })
  },
  warning(text, options = {}) {
    return open({ ...options, text, type: 'warning' })
  },
  error(text, options = {}) {
    return open({ ...options, text, type: 'error', duration: options.duration ?? 4200 })
  },
}
