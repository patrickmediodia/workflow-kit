/**
 * @fileoverview Measurements that the browser tests take inside the page. The
 * tests evaluate this file, which defines them on the window.
 */

const AA = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

const shown = (selector) =>
  [...document.querySelectorAll(selector)].filter(
    (element) => element.getClientRects().length > 0,
  );

globalThis.probes = {
  panes: () => shown('.pane').length,

  /** Everything that scrolls, or could scroll, sideways. */
  sideways: () =>
    [document.scrollingElement, ...shown('.pane')]
      .filter((element) => element.scrollWidth > element.clientWidth)
      .map((element) => element.className || element.tagName),

  /** Controls whose target is smaller than this in either direction. */
  small: (size) =>
    shown('a, button')
      .filter((element) => {
        const box = element.getBoundingClientRect();
        return Math.round(Math.min(box.width, box.height)) < size;
      })
      .map((element) => element.textContent.trim() || element.ariaLabel),

  moving: () =>
    document.getAnimations().length +
    shown('a').filter(
      (element) => getComputedStyle(element).transitionDuration !== '0s',
    ).length,

  /** The drawing of each status sign, by the status. */
  signs: () =>
    Object.fromEntries(
      shown('.mark').map((sign) => {
        const shape = sign.firstElementChild;
        return [
          sign.classList[1],
          `${shape.tagName} ${shape.getAttribute('fill')}`,
        ];
      }),
    ),

  violations: async () => {
    const result = await globalThis.axe.run(document, {
      runOnly: {type: 'tag', values: AA},
    });
    return result.violations.map(
      (found) => `${found.id}: ${found.nodes[0].html}`,
    );
  },
};
