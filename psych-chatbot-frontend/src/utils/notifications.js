
export const requestNotificationPermission = async () => {
  if (!("Notification" in window)) {
    console.log("This browser does not support notifications.");
    return;
  }

  if (Notification.permission !== "granted") {
    await Notification.requestPermission();
  }
};

export const scheduleReminder = (entries) => {
  // Check if user already posted today
  const today = new Date().toDateString();
  const hasPostedToday = entries.some(
    (e) => new Date(e.created_at).toDateString() === today
  );

  if (hasPostedToday) return;

  // Check every hour if it's 8:00 PM (20:00)
  const checkTime = setInterval(() => {
    const now = new Date();
    if (now.getHours() === 20 && Notification.permission === "granted") {
      new Notification("SoulSync Reflection Time 🌙", {
        body: "How was your day? Take a moment to log your gratitude before sleep.",
        icon: "/favicon.ico",
      });
      // Ensure we don't spam the user
      clearInterval(checkTime);
    }
  }, 3600000); // Check every hour
};