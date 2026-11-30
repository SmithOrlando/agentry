import { createRouter, createWebHistory } from "vue-router";
import { setUnauthorizedHandler } from "./api.js";
import { t } from "./i18n.js";
import { loadSession, session } from "./session.js";

const routes = [
  { path: "/login", name: "login", component: () => import("./views/AuthView.vue"), props: { mode: "login" }, meta: { public: true } },
  { path: "/register", name: "register", component: () => import("./views/AuthView.vue"), props: { mode: "register" }, meta: { public: true } },
  // Opened from the confirmation email: works signed in or out.
  { path: "/verify", name: "verify", component: () => import("./views/VerifyView.vue"), meta: { public: true, title: "Confirm your email" } },
  {
    path: "/",
    component: () => import("./components/AppShell.vue"),
    children: [
      { path: "", name: "playground", component: () => import("./views/PlaygroundView.vue"), meta: { title: "Playground" } },
      { path: "whatsapp", name: "whatsapp", component: () => import("./views/WhatsAppView.vue"), meta: { title: "WhatsApp" } },
      { path: "inbox/:chatId?", name: "inbox", component: () => import("./views/InboxView.vue"), meta: { title: "Inbox" } },
      { path: "knowledge", name: "knowledge", component: () => import("./views/KnowledgeView.vue"), meta: { title: "Knowledge" } },
      {
        path: "settings",
        component: () => import("./components/SettingsLayout.vue"),
        children: [
          { path: "", redirect: { name: "settings-models" } },
          { path: "general", name: "settings-general", component: () => import("./views/settings/GeneralSettings.vue"), meta: { title: "General", lead: "Your workspace’s name, language, opening hours and appearance." } },
          { path: "models", name: "settings-models", component: () => import("./views/settings/ModelsSettings.vue"), meta: { title: "Models & API keys", lead: "Choose what powers your agents and connect your own providers." } },
          { path: "agents", name: "settings-agents", component: () => import("./views/settings/AgentsSettings.vue"), meta: { title: "Agents", lead: "Create agents and set rules they all follow." } },
          { path: "whatsapp", name: "settings-whatsapp", component: () => import("./views/settings/WhatsAppSettings.vue"), meta: { title: "WhatsApp", lead: "How agents behave on WhatsApp, and where providers should send messages." } },
          { path: "team", name: "settings-team", component: () => import("./views/settings/TeamSettings.vue"), meta: { title: "Team", lead: "Invite teammates to work the inbox and manage agents." } },
          { path: "billing", name: "settings-billing", component: () => import("./views/settings/BillingSettings.vue"), meta: { title: "Billing & usage", lead: "What you’ve used this month." } },
          { path: "security", name: "settings-security", component: () => import("./views/settings/SecuritySettings.vue"), meta: { title: "Security", lead: "Your password, data retention, export and the audit log." } },
        ],
      },
      {
        // Platform admin: settings for every workspace. Hidden from everyone else.
        path: "admin",
        component: () => import("./components/AdminLayout.vue"),
        meta: { platformAdmin: true },
        children: [
          { path: "", name: "admin-overview", component: () => import("./views/admin/AdminOverview.vue"), meta: { title: "Overview", lead: "Every workspace on this server, and what still needs setting up." } },
          { path: "model", name: "admin-model", component: () => import("./views/admin/AdminModel.vue"), meta: { title: "Default model", lead: "The AI model every workspace uses until it adds its own API key." } },
          { path: "agents", name: "admin-agents", component: () => import("./views/admin/AdminAgents.vue"), meta: { title: "Starter agents", lead: "The agents each new workspace starts with, and which one answers new chats." } },
          { path: "whatsapp", name: "admin-whatsapp", component: () => import("./views/admin/AdminWhatsApp.vue"), meta: { title: "WhatsApp server", lead: "A shared Evolution API server, so people link a number by scanning a QR code." } },
          { path: "email", name: "admin-email", component: () => import("./views/admin/AdminEmail.vue"), meta: { title: "Email", lead: "The SMTP server Agentry sends confirmation emails from." } },
          { path: "signup", name: "admin-signup", component: () => import("./views/admin/AdminSignup.vue"), meta: { title: "Sign-up", lead: "Who can create an account, and whether they confirm their email first." } },
          { path: "users", name: "admin-users", component: () => import("./views/admin/AdminUsers.vue"), meta: { title: "Users", lead: "Everyone with an account, across all workspaces." } },
        ],
      },
    ],
  },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

const router = createRouter({ history: createWebHistory(), routes });

router.beforeEach(async (to) => {
  if (!session.loaded) await loadSession();
  if (to.meta.public) return session.user && to.name === "login" ? { name: "playground" } : true;
  if (!session.user) return { name: "login", query: { next: to.fullPath } };
  if (to.matched.some((r) => r.meta.platformAdmin) && !session.user.is_platform_admin) return { name: "playground" };
  return true;
});

router.afterEach((to) => {
  document.title = to.meta.title ? `${t(to.meta.title)} · Agentry` : "Agentry";
});

// Any API call that comes back 401 (session expired) sends the user to the login page.
setUnauthorizedHandler(() => {
  session.user = null;
  if (router.currentRoute.value.name !== "login") router.push({ name: "login", query: { next: router.currentRoute.value.fullPath } });
});

export default router;
