/**
 * AgriTrust 365 - Service Worker
 * Phase 5.2: PWA Offline-first functionality
 * 
 * Enables:
 * - Offline dashboard access
 * - Offline claim draft creation
 * - Background sync for claim submissions
 * - Cache management
 */

const CACHE_NAME = 'agritrust-v1.0.0';
const OFFLINE_URL = '/offline.html';

// Assets to cache for offline access
const STATIC_ASSETS = [
    '/',
    '/static/manifest.json',
    '/static/css/style.css',
    '/login',
    '/offline.html'
];

// Dynamic cache patterns (will be cached on first request)
const CACHEABLE_PATTERNS = [
    /\/static\/.*/,
    /\/templates\/.*/,
    /\.css$/,
    /\.js$/,
    /\.png$/,
    /\.jpg$/,
    /\.svg$/,
    /\.woff2?$/
];

// API patterns that should NOT be cached
const API_PATTERNS = [
    /\/api\/.*/,
    /\/claim\/.*\/decision/
];

/**
 * Install Event - Cache static assets
 */
self.addEventListener('install', (event) => {
    console.log('[SW] Installing Service Worker...');
    
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then((cache) => {
                console.log('[SW] Caching static assets');
                return cache.addAll(STATIC_ASSETS);
            })
            .then(() => {
                console.log('[SW] Service Worker installed successfully');
                return self.skipWaiting();
            })
            .catch((error) => {
                console.error('[SW] Install failed:', error);
            })
    );
});

/**
 * Activate Event - Clean up old caches
 */
self.addEventListener('activate', (event) => {
    console.log('[SW] Activating Service Worker...');
    
    event.waitUntil(
        caches.keys()
            .then((cacheNames) => {
                return Promise.all(
                    cacheNames
                        .filter((name) => name !== CACHE_NAME)
                        .map((name) => {
                            console.log('[SW] Deleting old cache:', name);
                            return caches.delete(name);
                        })
                );
            })
            .then(() => {
                console.log('[SW] Service Worker activated');
                return self.clients.claim();
            })
    );
});

/**
 * Fetch Event - Network-first with cache fallback
 */
self.addEventListener('fetch', (event) => {
    const requestUrl = new URL(event.request.url);
    
    // Skip API requests - always go to network
    if (API_PATTERNS.some(pattern => pattern.test(requestUrl.pathname))) {
        return;
    }
    
    // Handle POST requests (like claim submissions)
    if (event.request.method === 'POST') {
        event.respondWith(handlePostRequest(event.request));
        return;
    }
    
    // Network-first strategy for HTML pages
    if (event.request.mode === 'navigate') {
        event.respondWith(
            fetch(event.request)
                .then((response) => {
                    // Cache successful responses
                    if (response.ok) {
                        const responseClone = response.clone();
                        caches.open(CACHE_NAME).then((cache) => {
                            cache.put(event.request, responseClone);
                        });
                    }
                    return response;
                })
                .catch(() => {
                    // Return cached version or offline page
                    return caches.match(event.request)
                        .then((cached) => {
                            return cached || caches.match(OFFLINE_URL);
                        });
                })
        );
        return;
    }
    
    // Cache-first for static assets
    if (CACHEABLE_PATTERNS.some(pattern => pattern.test(requestUrl.pathname))) {
        event.respondWith(
            caches.match(event.request)
                .then((cached) => {
                    if (cached) {
                        return cached;
                    }
                    return fetch(event.request)
                        .then((response) => {
                            if (response.ok) {
                                const responseClone = response.clone();
                                caches.open(CACHE_NAME).then((cache) => {
                                    cache.put(event.request, responseClone);
                                });
                            }
                            return response;
                        });
                })
        );
        return;
    }
});

/**
 * Handle POST requests - Queue for later if offline
 */
async function handlePostRequest(request) {
    try {
        // Try to send immediately
        const response = await fetch(request.clone());
        return response;
    } catch (error) {
        // Offline - queue the request
        console.log('[SW] Offline - queuing POST request');
        
        const formData = await request.clone().formData();
        const data = {};
        formData.forEach((value, key) => {
            data[key] = value;
        });
        
        // Store in IndexedDB for later sync
        await queueOfflineRequest({
            url: request.url,
            method: request.method,
            data: data,
            timestamp: Date.now()
        });
        
        // Return a "queued" response
        return new Response(
            JSON.stringify({
                success: true,
                offline: true,
                message: 'Votre demande a été enregistrée et sera envoyée automatiquement.'
            }),
            {
                status: 202,
                headers: { 'Content-Type': 'application/json' }
            }
        );
    }
}

/**
 * Background Sync - Send queued requests when online
 */
self.addEventListener('sync', (event) => {
    if (event.tag === 'sync-claims') {
        console.log('[SW] Background sync triggered');
        event.waitUntil(syncOfflineRequests());
    }
});

/**
 * Queue offline request in IndexedDB
 */
async function queueOfflineRequest(requestData) {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open('agritrust-offline', 1);
        
        request.onupgradeneeded = (event) => {
            const db = event.target.result;
            if (!db.objectStoreNames.contains('pending-requests')) {
                db.createObjectStore('pending-requests', { keyPath: 'timestamp' });
            }
        };
        
        request.onsuccess = (event) => {
            const db = event.target.result;
            const tx = db.transaction('pending-requests', 'readwrite');
            const store = tx.objectStore('pending-requests');
            
            store.add(requestData);
            
            tx.oncomplete = () => resolve();
            tx.onerror = () => reject(tx.error);
        };
        
        request.onerror = () => reject(request.error);
    });
}

/**
 * Sync all pending offline requests
 */
async function syncOfflineRequests() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open('agritrust-offline', 1);
        
        request.onsuccess = async (event) => {
            const db = event.target.result;
            
            if (!db.objectStoreNames.contains('pending-requests')) {
                resolve();
                return;
            }
            
            const tx = db.transaction('pending-requests', 'readwrite');
            const store = tx.objectStore('pending-requests');
            const allRequests = store.getAll();
            
            allRequests.onsuccess = async () => {
                const pending = allRequests.result;
                console.log(`[SW] Syncing ${pending.length} pending requests`);
                
                for (const req of pending) {
                    try {
                        // Build form data
                        const formData = new FormData();
                        Object.entries(req.data).forEach(([key, value]) => {
                            formData.append(key, value);
                        });
                        
                        const response = await fetch(req.url, {
                            method: req.method,
                            body: formData
                        });
                        
                        if (response.ok) {
                            // Remove from queue
                            store.delete(req.timestamp);
                            console.log('[SW] Synced request:', req.url);
                            
                            // Notify clients
                            notifyClients('sync-complete', {
                                url: req.url,
                                success: true
                            });
                        }
                    } catch (error) {
                        console.error('[SW] Sync failed for:', req.url, error);
                    }
                }
                
                resolve();
            };
        };
        
        request.onerror = () => reject(request.error);
    });
}

/**
 * Notify all clients about sync events
 */
async function notifyClients(type, data) {
    const clients = await self.clients.matchAll({ type: 'window' });
    clients.forEach((client) => {
        client.postMessage({ type, data });
    });
}

/**
 * Message handler for client communication
 */
self.addEventListener('message', (event) => {
    if (event.data.type === 'SKIP_WAITING') {
        self.skipWaiting();
    }
    
    if (event.data.type === 'GET_CACHE_STATUS') {
        getCacheStatus().then((status) => {
            event.ports[0].postMessage(status);
        });
    }
    
    if (event.data.type === 'CLEAR_CACHE') {
        caches.delete(CACHE_NAME).then(() => {
            event.ports[0].postMessage({ success: true });
        });
    }
});

/**
 * Get current cache status
 */
async function getCacheStatus() {
    const cache = await caches.open(CACHE_NAME);
    const keys = await cache.keys();
    return {
        cacheName: CACHE_NAME,
        itemCount: keys.length,
        urls: keys.map(req => req.url)
    };
}

/**
 * Push notification handler
 */
self.addEventListener('push', (event) => {
    if (!event.data) return;
    
    const data = event.data.json();
    
    const options = {
        body: data.body || 'Nouvelle notification AgriTrust',
        icon: '/static/icons/icon-192x192.png',
        badge: '/static/icons/badge-72x72.png',
        vibrate: [200, 100, 200],
        tag: data.tag || 'agritrust-notification',
        renotify: true,
        data: {
            url: data.url || '/'
        }
    };
    
    event.waitUntil(
        self.registration.showNotification('AgriTrust 365', options)
    );
});

/**
 * Notification click handler
 */
self.addEventListener('notificationclick', (event) => {
    event.notification.close();
    
    const urlToOpen = event.notification.data.url || '/';
    
    event.waitUntil(
        self.clients.matchAll({ type: 'window' })
            .then((clients) => {
                // Focus existing window if available
                for (const client of clients) {
                    if (client.url === urlToOpen && 'focus' in client) {
                        return client.focus();
                    }
                }
                // Open new window
                if (self.clients.openWindow) {
                    return self.clients.openWindow(urlToOpen);
                }
            })
    );
});

console.log('[SW] Service Worker script loaded');
