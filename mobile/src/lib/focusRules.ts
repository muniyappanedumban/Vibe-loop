/** Focus Viewing: hidden only while the admin switch is on, the person turned it on, and staff list this panel. */
export const focusHides = (features: Record<string, unknown> | null | undefined, on: boolean, panels: string[] | null, panel: string) => features?.focusViewing === true && on && !!panels?.includes(panel);
