import { useEffect, useState } from "react";
import api from "../lib/api";
import { Label } from "./ui/label";
import { Textarea } from "./ui/textarea";
import { Button } from "./ui/button";

const CAMPI = [
  { key: "msg_privacy", label: "Messaggio privacy", hint: "Inviato col link privacy" },
  { key: "msg_pronto", label: "Messaggio 'pronto per il ritiro'", hint: "Inviato quando la riparazione passa a Pronto" },
  { key: "msg_promemoria", label: "Promemoria ritiro (dopo 7 giorni)", hint: "Se il cliente non ritira entro 7 giorni dall'avviso" },
  { key: "msg_recensione", label: "Richiesta recensione", hint: "Inviata 5 secondi dopo la consegna del dispositivo" },
  { key: "msg_vincolo", label: "Scadenza vincolo telefonia (30 gg prima)", hint: "Per Mobile/Fisso con vincolo > 0 mesi" },
  { key: "msg_offerta_annuale", label: "Scadenza offerta annuale (30 gg prima)", hint: "Per Mobile/Fisso con vincolo 0: ogni anno dall'attivazione" },
  { key: "msg_rinnovo_energia", label: "Rinnovo contratto luce/gas (60 gg prima)", hint: "Inviato al 10° mese dall'attivazione del contratto energia" },
  { key: "msg_truffe", label: "Attenzione alle truffe (2 gg dopo 'cambio effettuato')", hint: "Inviato una volta per numero di telefono, 2 giorni dopo che il contratto passa a 'cambio effettuato'. *testo* = grassetto, _testo_ = corsivo" },
  { key: "msg_richiesta_documenti", label: "Richiesta documenti (su richiesta Switcho)", hint: "Parte da solo quando Switcho chiede documenti che non abbiamo; il file che il cliente manda in chat va in automatico nel gruppo" },
  { key: "msg_bollette", label: "Invito a inviare le bollette (20 gg in Centro Alert)", hint: "Inviato una volta ai clienti in alert rinnovo da 20 giorni e non ancora lavorati" },
  { key: "msg_compleanno", label: "Auguri di compleanno (ore 9:00)", hint: "Inviato una volta l'anno il giorno del compleanno (data di nascita o codice fiscale) dal numero del negozio. Variabili: {nome} {cognome} {negozio}" },
  { key: "msg_conferma_link", label: "Conferma link/plico fornitore (richiesta Switcho)", hint: "Inviato al cliente dal numero del negozio quando Switcho chiede di confermare il link o il plico del fornitore. Variabili: {nome} {negozio} {fornitore}" },
  { key: "msg_ricambio_arrivato", label: "Ricambio arrivato (riparazioni)", hint: "Inviato quando segni il ricambio come arrivato. Variabili: {nome} {dispositivo} {negozio}" },
  { key: "msg_disponibile", label: "Articolo disponibile in negozio (avviso manuale)", hint: "Tasto 'Avvisa disponibile' in scheda cliente. Variabili: {nome} {articolo} {saldo} {negozio}" },
  { key: "msg_vendita_ordinato", label: "Vendita: telefono ordinato", hint: "Inviato alla registrazione di una vendita con ordine. Variabili: {nome} {articolo} {negozio}" },
  { key: "msg_vendita_arrivato", label: "Vendita: telefono arrivato", hint: "Inviato quando il telefono venduto arriva in negozio. Variabili: {nome} {articolo} {saldo} {negozio}" },
  { key: "msg_ordine_arrivato", label: "Ordine accessori/prodotto arrivato", hint: "Inviato quando il prodotto ordinato viene caricato in magazzino. Variabili: {nome} {articolo} {saldo} {negozio}" },
  { key: "msg_sollecito_ritiro", label: "Sollecito ritiro telefono venduto", hint: "Inviato se il telefono arrivato non viene ritirato dopo alcuni giorni. Variabili: {nome} {articolo} {saldo} {negozio}" },
  { key: "msg_firma_ritiro", label: "Firma bolla ritiro usato (link + OTP)", hint: "Inviato al cliente per firmare la bolla del telefono ritirato. Variabili: {nome} {articolo} {negozio} {bolla} {valore} {link_firma} {otp} {minuti}" },
  { key: "msg_grazie_bolletta", label: "Grazie per la bolletta ricevuta", hint: "Risposta automatica quando il cliente manda una bolletta su WhatsApp. Variabili: {nome}" },
  { key: "msg_grazie_documento", label: "Grazie per il documento ricevuto", hint: "Risposta automatica quando il cliente manda un documento. Variabili: {nome}" },
  { key: "msg_grazie_altro", label: "Grazie per il file ricevuto (altro)", hint: "Risposta automatica per file non riconosciuti. Variabili: {nome}" },
];

export const MSG_KEYS = CAMPI.map((c) => c.key);
export default function StoreMessaggiEditor({ form, setForm }) {
  const [defaults, setDefaults] = useState(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    api.get("/messaggi-default").then((r) => setDefaults(r.data)).catch(() => {});
  }, []);

  return (
    <div className="rounded-xl border border-slate-200 p-3" data-testid="store-messaggi-editor">
      <button type="button" onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between text-left"
              data-testid="store-messaggi-toggle">
        <span className="text-sm font-semibold text-slate-800">Testi messaggi WhatsApp del negozio</span>
        <span className="text-xs text-slate-500">{open ? "Nascondi" : "Personalizza"}</span>
      </button>
      {open && (
        <div className="mt-3 space-y-4">
          <p className="text-xs text-slate-500">
            Lascia vuoto per usare il testo standard. Segnaposto disponibili:{" "}
            {(defaults?.placeholders || []).map((p) => <code key={p} className="mr-1 rounded bg-slate-100 px-1">{p}</code>)}
          </p>
          {CAMPI.map((c) => (
            <div key={c.key} className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label className="text-xs font-semibold uppercase tracking-wide text-slate-500">{c.label}</Label>
                {defaults && (
                  <Button type="button" variant="ghost" size="sm" className="h-6 text-xs"
                          onClick={() => setForm({ ...form, [c.key]: defaults.defaults[c.key] })} data-testid={`store-msg-default-${c.key}`}>
                    Usa testo standard
                  </Button>
                )}
              </div>
              <Textarea rows={4} value={form[c.key] || ""} placeholder={defaults?.defaults[c.key] || ""}
                        onChange={(e) => setForm({ ...form, [c.key]: e.target.value })} data-testid={`store-msg-${c.key}`} />
              <p className="text-[11px] text-slate-400">{c.hint}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
