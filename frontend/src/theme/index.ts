// OWNED BY FE-THEME. Contract: export installTheme(): void — called once after pinia is installed.
// It must watch useSessionStore().appearance and apply CSS variables/attributes on <html>, and cache
// the resolved result in localStorage 'bloomscroll.themeCache' as
// { vars: Record<string,string>, attrs: Record<string,string> } for the pre-paint script in index.html.
export function installTheme(): void {}
