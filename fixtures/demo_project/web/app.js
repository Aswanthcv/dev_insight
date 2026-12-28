// Entry point for the billing demo page.
import { loadCart, addItem, describeCart, cartTotal } from './cart.js';
import { formatMoney, formatPercent } from './format.js';

const RATE = 0.2;

function render(cart) {
  const target = document.getElementById('cart-summary');
  if (!target) return;
  target.textContent = describeCart(cart);
}

function bindAddButtons(cart) {
  document.querySelectorAll('[data-add-sku]').forEach((button) => {
    button.addEventListener('click', () => {
      const sku = button.getAttribute('data-add-sku');
      const price = Number(button.getAttribute('data-price') || '0');
      addItem(cart, sku, 1, price);
      render(cart);
    });
  });
}

export function boot() {
  const cart = loadCart();
  render(cart);
  bindAddButtons(cart);

  const rateLabel = document.getElementById('tax-rate');
  if (rateLabel) rateLabel.textContent = formatPercent(RATE);

  const totalLabel = document.getElementById('cart-total');
  if (totalLabel) totalLabel.textContent = formatMoney(cartTotal(cart, RATE));
}

document.addEventListener('DOMContentLoaded', boot);
