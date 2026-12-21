export const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME || "PayMind AI";
export const APP_SHORT_NAME = APP_NAME.replace(/\s+AI$/i, "").trim() || APP_NAME;
export const APP_INITIAL = APP_NAME.trim().charAt(0).toUpperCase() || "P";
