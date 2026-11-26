/* ShimmyCAD MCP how-to page: the tool finder, and room for the header that stays on top.
   Used by index.html as it is. The copy of the page inside the download has it built in. */
(function () {
  document.documentElement.classList.add('js');
  var find = document.getElementById('find');
  if (find) find.addEventListener('input', function () {
    var term = find.value.trim().toLowerCase();
    document.querySelectorAll('#tools details').forEach(function (group) {
      var hits = 0;
      group.querySelectorAll('tbody tr').forEach(function (row) {
        var show = !term || row.textContent.toLowerCase().indexOf(term) > -1;
        row.hidden = !show; if (show) hits++;
      });
      group.hidden = !hits; group.open = !!term && hits > 0;
    });
  });
  var header = document.querySelector('.app-header');
  function measure() { document.documentElement.style.setProperty('--header-height', header.offsetHeight + 'px'); }
  window.addEventListener('resize', measure);
  measure();
})();
