// Money formatting helpers shared by the billing front end.

const CURRENCY = 'GBP';

export function formatMoney(value) {
  const rounded = Math.round(value * 100) / 100;
  return new Intl.NumberFormat('en-GB', {
    style: 'currency',
    currency: CURRENCY,
  }).format(rounded);
}

export function formatPercent(rate) {
  return `${Math.round(rate * 1000) / 10}%`;
}

export function parseMoney(text) {
  const cleaned = String(text).replace(/[^0-9.-]/g, '');
  const value = Number.parseFloat(cleaned);
  return Number.isFinite(value) ? value : 0;
}
