(() => {
  // A fragment is never sent in an HTTP request; clear it from the visible URL after prefilling.
  const hash=location.hash.slice(1).toLowerCase();
  if (/^[0-9a-f]{24}$/.test(hash)) {
    const input=document.querySelector('input[name="code"]');
    if(input) input.value=hash;
    history.replaceState(null,"",location.pathname);
  }
})();
