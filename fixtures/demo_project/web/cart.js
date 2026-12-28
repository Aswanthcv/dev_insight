// Shopping cart state for the billing demo front end.
import { formatMoney } from './format.js';

const STORAGE_KEY = 'billing-cart';

export function loadCart() {
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (!raw) return [];
  try {
    return JSON.parse(raw);
  } catch (err) {
    console.warn('cart payload was not valid JSON', err);
    return [];
  }
}

export function saveCart(items) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
}

export function addItem(cart, sku, quantity, unitPrice) {
  const existing = cart.find((row) => row.sku === sku);
  if (existing) {
    existing.quantity += quantity;
  } else {
    cart.push({ sku, quantity, unitPrice });
  }
  saveCart(cart);
  return cart;
}

export function removeItem(cart, sku) {
  const next = cart.filter((row) => row.sku !== sku);
  saveCart(next);
  return next;
}

export function cartSubtotal(cart) {
  return cart.reduce((sum, row) => sum + row.unitPrice * row.quantity, 0);
}

export function cartTotal(cart, rate) {
  return cartSubtotal(cart) * (1 + rate);
}

export function describeCart(cart) {
  if (!cart.length) return 'Cart is empty';
  return `${cart.length} item(s) · ${formatMoney(cartTotal(cart, 0.2))}`;
}
