importScripts('https://www.gstatic.com/firebasejs/12.10.0/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/12.10.0/firebase-messaging-compat.js');

self.addEventListener('install', (event) => {
  console.log("⚙️ SW instalado");
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  console.log("🚀 SW activado");
  event.waitUntil(self.clients.claim());
});

firebase.initializeApp({
  apiKey: "AIzaSyBTJ0GJ1rBdtstvnbq-apkPEH7HzwOBnUw",
  authDomain: "temperaturelab-4ba8b.firebaseapp.com",
  projectId: "temperaturelab-4ba8b",
  messagingSenderId: "563995311432",
  appId: "1:563995311432:web:366e4938a55b9968b9877d"
});

const messaging = firebase.messaging();

messaging.onBackgroundMessage(function(payload) {
  console.log("Mensaje en segundo plano:", payload);

  self.registration.showNotification(payload.notification.title, {
    body: payload.notification.body,
  });
});