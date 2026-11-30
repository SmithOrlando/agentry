// One section of the platform settings (/admin pages), on top of useSettingsForm.
// Secret fields come back from the API as `<field>_set: true`; the form keeps an empty
// `<field>` input next to it, so typing a value replaces the secret and leaving it blank keeps it.
import { get, put } from "../api.js";
import { useSettingsForm } from "./useSettingsForm.js";

function withSecretInputs(data) {
  const out = { ...data };
  for (const k of Object.keys(data)) if (k.endsWith("_set")) out[k.slice(0, -4)] = "";
  return out;
}

export function useAdminSection(section) {
  return useSettingsForm(
    async () => withSecretInputs((await get("/admin/settings"))[section]),
    async (form) => {
      const saved = await put(`/admin/settings/${section}`, form);
      Object.keys(form).forEach((k) => delete form[k]);
      Object.assign(form, withSecretInputs(saved));
    },
  );
}
