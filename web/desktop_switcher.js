(() => {
  'use strict';

  const STORAGE_KEY = 'chimera.desktop.profile';
  const status = document.querySelector('#status');
  const profiles = document.querySelector('#profiles');
  let catalog = null;

  async function loadCatalog() {
    const response = await fetch('desktop_profiles.json', { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    catalog = await response.json();
    render();
  }

  function render() {
    const current = localStorage.getItem(STORAGE_KEY) || catalog.default;
    profiles.replaceChildren();
    for (const profile of catalog.profiles) {
      const card = document.createElement('article');
      card.className = 'card';
      card.style.padding = '20px';
      const heading = document.createElement('h2');
      heading.textContent = `${profile.icon ? profile.icon + ' ' : ''}${profile.title}`;
      const description = document.createElement('p');
      description.textContent = profile.description;
      const metadata = document.createElement('p');
      const small = document.createElement('small');
      small.textContent = `${profile.family} · ${profile.mode}`;
      metadata.append(small);
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.profile = profile.id;
      button.setAttribute('aria-pressed', String(profile.id === current));
      button.textContent = profile.id === current ? 'Selected profile' : 'Select profile';
      card.append(heading, description, metadata, button);
      profiles.append(card);
    }
    const selected = catalog.profiles.find(profile => profile.id === current);
    status.textContent = `Selected preview: ${selected ? selected.title : current}. Native sessions require an installed and authorized backend.`;
  }
  profiles.addEventListener('click', event => {
    const button = event.target.closest('[data-profile]');
    if (!button || !catalog) return;
    try { localStorage.setItem(STORAGE_KEY, button.dataset.profile); } catch (error) { status.textContent = `Could not save selection: ${error.message}`; return; }
    window.dispatchEvent(new CustomEvent('chimera-desktop-change', {
      detail: { id: button.dataset.profile }
    }));
    render();
  });

  loadCatalog().catch(error => {
    status.textContent = `Desktop catalog unavailable: ${error.message}`;
  });
})();
