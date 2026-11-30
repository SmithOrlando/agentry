import { createApp } from "vue";
import App from "./App.vue";
import { t, tm, tn } from "./i18n.js";
import router from "./router.js";
import "./styles/app.css";

const app = createApp(App);
// t / tn / tm are usable in every template without importing them.
Object.assign(app.config.globalProperties, { t, tn, tm });
app.use(router).mount("#app");
