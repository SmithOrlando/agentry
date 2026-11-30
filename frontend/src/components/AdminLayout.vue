<template>
  <nav class="settings-nav" :aria-label="t('Admin')">
    <span class="nav-kicker"><AppIcon name="shield" size="16" />{{ t("Platform admin") }}</span>
    <RouterLink v-for="s in sections" :key="s.name" :to="{ name: s.name }" :exact-active-class="s.exact ? 'active' : ''"
                :active-class="s.exact ? '' : 'active'">
      <AppIcon :name="s.icon" size="18" />{{ t(s.label) }}
    </RouterLink>
  </nav>
  <div class="settings-main">
    <main class="settings-body">
      <div class="settings-col">
        <header>
          <span class="muted crumb">{{ t("Admin · applies to every workspace") }}</span>
          <h1 style="margin-top:6px">{{ t(route.meta.title) }}</h1>
          <p class="muted lead">{{ t(route.meta.lead) }}</p>
        </header>
        <RouterView />
      </div>
    </main>
  </div>
</template>

<script setup>
import { useRoute } from "vue-router";
import AppIcon from "./AppIcon.vue";

const route = useRoute();
const sections = [
  { name: "admin-overview", label: "Overview", icon: "bolt", exact: true },
  { name: "admin-model", label: "Default model", icon: "key" },
  { name: "admin-agents", label: "Starter agents", icon: "spark" },
  { name: "admin-whatsapp", label: "WhatsApp server", icon: "qr" },
  { name: "admin-email", label: "Email", icon: "mail" },
  { name: "admin-signup", label: "Sign-up", icon: "user" },
  { name: "admin-users", label: "Users", icon: "globe" },
];
</script>

<style scoped>
.crumb { font-weight: 600; font-size: 13px; }
.lead { margin-top: 6px; font-size: 15px; }
.nav-kicker { display: flex; align-items: center; gap: 8px; padding: 6px 12px 10px; font-size: 12px; font-weight: 700; color: var(--mut); }
</style>
