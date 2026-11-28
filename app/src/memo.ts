/**
 * Printable cash memo. One HTML template, sized for 80 mm receipt printers but fine on A4 too.
 * Web: prints via a hidden iframe. Android/iOS: system print dialog (any Wi-Fi/USB printer or "Save as PDF"),
 * or a PDF file shared to WhatsApp/Messenger.
 */
import * as Print from 'expo-print';
import * as Sharing from 'expo-sharing';
import { Platform } from 'react-native';

import { Business, Sale } from './api';

export interface MemoLabels {
  invoice: string; customer: string; qty: string; total: string; subtotal: string; discount: string;
  paid: string; due: string; totalDueNow: string; thanks: string; phone: string;
}

const esc = (s: string | null | undefined) =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));

export function memoHtml(sale: Sale, biz: Business, ownerPhone: string, L: MemoLabels,
  money: (v: string | number) => string, num: (v: string | number) => string) {
  const rows = sale.items.map((i) => `
    <tr><td>${esc(i.product_name)}<br><small>${num(i.qty)} × ${money(i.unit_price)}</small></td>
        <td class="r">${money(i.line_total)}</td></tr>`).join('');
  const line = (label: string, value: string, bold = false) =>
    `<tr${bold ? ' class="b"' : ''}><td>${label}</td><td class="r">${value}</td></tr>`;
  const c = sale.customer;
  return `<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(sale.invoice_no)}</title>
<style>
  @page { margin: 6mm; }
  body { font-family: 'Noto Sans Bengali', 'Hind Siliguri', 'Kalpurush', sans-serif; color: #111; margin: 0; }
  .memo { max-width: 76mm; margin: 0 auto; font-size: 12px; }
  h1 { font-size: 17px; text-align: center; margin: 0 0 2px; }
  .c { text-align: center; } .muted { color: #555; }
  table { width: 100%; border-collapse: collapse; margin-top: 6px; }
  td { padding: 3px 0; vertical-align: top; } .r { text-align: right; white-space: nowrap; }
  .items td { border-bottom: 1px dashed #bbb; }
  .b td { font-weight: 700; font-size: 13px; border-top: 1px solid #111; }
  .due td { color: #b91c1c; font-weight: 700; }
  hr { border: 0; border-top: 1px dashed #999; margin: 8px 0; }
</style></head><body><div class="memo">
  <h1>${esc(biz.name)}</h1>
  ${biz.address ? `<div class="c muted">${esc(biz.address)}</div>` : ''}
  <div class="c muted">${L.phone}: ${esc(ownerPhone)}</div>
  <hr>
  <div>${L.invoice}: <b>${esc(sale.invoice_no)}</b> &nbsp; ${esc(sale.sale_date)}</div>
  ${c ? `<div>${L.customer}: <b>${esc(c.name)}</b>${c.phone ? ` (${esc(c.phone)})` : ''}</div>` : ''}
  <table class="items">${rows}</table>
  <table>
    ${line(L.subtotal, money(sale.subtotal))}
    ${Number(sale.discount) > 0 ? line(L.discount, '- ' + money(sale.discount)) : ''}
    ${line(L.total, money(sale.total), true)}
    ${line(L.paid, money(sale.paid))}
    ${Number(sale.due) > 0 ? `<tr class="due"><td>${L.due}</td><td class="r">${money(sale.due)}</td></tr>` : ''}
    ${c && Number(c.balance) > 0 ? `<tr class="due"><td>${L.totalDueNow}</td><td class="r">${money(c.balance)}</td></tr>` : ''}
  </table>
  <hr><div class="c">${L.thanks}</div>
</div></body></html>`;
}

export async function printMemo(html: string) {
  if (Platform.OS === 'web') {
    const frame = document.createElement('iframe');
    frame.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0';
    document.body.appendChild(frame);
    const doc = frame.contentWindow!.document;
    doc.open(); doc.write(html); doc.close();
    setTimeout(() => {
      frame.contentWindow!.focus();
      frame.contentWindow!.print();
      setTimeout(() => frame.remove(), 1000);
    }, 300);
    return;
  }
  await Print.printAsync({ html });
}

/** Native only: create a PDF and open the share sheet (WhatsApp, Messenger, Drive…). */
export async function shareMemoPdf(html: string, fileTitle: string, itemCount: number) {
  // receipt-shaped page (~80 mm wide); long memos flow onto extra pages
  const { uri } = await Print.printToFileAsync({ html, width: 300, height: Math.max(420, 330 + itemCount * 38) });
  await Sharing.shareAsync(uri, { mimeType: 'application/pdf', UTI: 'com.adobe.pdf', dialogTitle: fileTitle });
}
