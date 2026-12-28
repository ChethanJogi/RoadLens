/* Static (download) build: explicit offline demo mode.
   When the site is served by the FastAPI backend, the backend replaces this file
   with ROADLENS_API_MODE = true and ROADLENS_DEMO_MODE = false. */
window.ROADLENS_API_MODE = false;
window.ROADLENS_DEMO_MODE = true;
