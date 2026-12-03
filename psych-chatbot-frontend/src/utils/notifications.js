export const requestNotificationPermission = async () => {
  if (!("Notification" in window)) {
    console.log("This browser does not support notifications.");
    return;
  }

  if (Notification.permission === "default") {
    try {
      await Notification.requestPermission();
    } catch (error) {
      console.log("Notification permission request failed:", error);
    }
  }
};

/**
 * Schedule a single evening reminder and return a cleanup function.
 * Without push infrastructure this only fires while the app is open.
 */
export const scheduleReminder = (entries) => {
  if (!("Notification" in window)) return () => {};

  const today = new Date().toDateString();
  const hasPostedToday = (entries || []).some(
    (entry) => new Date(entry.created_at).toDateString() === today
  );
  if (hasPostedToday) return () => {};

  const now = new Date();
  const target = new Date();
  target.setHours(20, 0, 0, 0);
  if (target <= now) target.setDate(target.getDate() + 1);

  const timeout = setTimeout(() => {
    if (Notification.permission === "granted") {
      new Notification("SoulSync Reflection Time 🌙", {
        body: "How was your day? Take a moment to log your gratitude before sleep.",
        icon: "/icon.svg",
      });
    }
  }, target.getTime() - now.getTime());

  return () => clearTimeout(timeout);
};
