<template>
  <Teleport to="body">
    <TransitionGroup name="message" tag="div" class="message-stack">
      <div v-for="item in messages" :key="item.id" :class="['message-item', item.type]" role="status">
        <span class="message-dot"></span>
        <span class="message-text">{{ item.text }}</span>
        <button class="message-close" type="button" aria-label="关闭提示" @click="message.close(item.id)">×</button>
      </div>
    </TransitionGroup>
  </Teleport>
</template>

<script setup>
import { message, messages } from '@/utils/message.js'
</script>

<style scoped>
.message-stack {
  position: fixed;
  top: 18px;
  right: 22px;
  z-index: 3000;
  display: grid;
  gap: 10px;
  width: min(360px, calc(100vw - 32px));
  pointer-events: none;
}

.message-item {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 10px;
  min-height: 42px;
  padding: 10px 12px;
  color: var(--text);
  pointer-events: auto;
  background: color-mix(in srgb, var(--bg-card-strong) 92%, transparent);
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  box-shadow: var(--shadow);
  backdrop-filter: blur(14px);
}

.message-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--primary);
}

.message-item.success .message-dot {
  background: var(--success);
}

.message-item.warning .message-dot {
  background: var(--warning);
}

.message-item.error .message-dot {
  background: var(--danger);
}

.message-text {
  overflow-wrap: anywhere;
  font-size: 13px;
  font-weight: 600;
}

.message-close {
  width: 24px;
  height: 24px;
  color: var(--text-dim);
  background: transparent;
  border-radius: 999px;
}

.message-close:hover {
  color: var(--text);
  background: rgba(148, 163, 184, 0.12);
}

.message-enter-active,
.message-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.message-enter-from,
.message-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.98);
}

.message-move {
  transition: transform 0.18s ease;
}
</style>
