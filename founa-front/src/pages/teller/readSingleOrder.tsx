// src/pages/teller/ReadSingleOrder.tsx
// Route : /teller/readsingleorder/:commande_id (ou :uid)
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, RefreshCw, ShoppingCart, Package, CalendarDays, Plane, Ship, FileText, AlertTriangle, Tag, CheckCircle2 } from "lucide-react";
import { GetSingleCommande } from "../../services/order.service";

type Amount = number | string | null;
interface Commande {
  commande_id: string;
  nom: string;
  images: unknown;
  quantite: number;
  prix_total: Amount;
  statut: string;
  date_paiement?: string | null;
  details: string | null;
  code_promo: string | null;
  status_code_promo: string | null;
  option_envoie: string | null;
  cout_envoie_maritime: Amount;
  temps_envoie_maritime: string | null;
  cout_envoie_aérienne: Amount;
  temps_envoie_aérienne: string | null;
  view: string;
  payment_date: string | null;
  created_date: string | null;
  updated_date: string | null;
}
function money(value: Amount | undefined): string {
  if (value == null || String(value).trim() === "") return "Non renseigné";
  const n = Number(value);
  return Number.isFinite(n) ? `${n.toLocaleString("fr-FR", { maximumFractionDigits: 2 })} FCFA` : "Non renseigné";
}
function normalize(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim().toLowerCase();
}
// Le backend fourni utilise datetime.utcnow() pour les dates sans fuseau.
function formatDate(value: string | null | undefined): string {
  if (!value || value === "None") return "Non renseignée";
  let iso = value.trim().replace(" ", "T").replace(/(\.\d{3})\d+/, "$1");
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(iso)) iso += "Z";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "Non renseignée" : d.toLocaleString("fr-FR", {
    day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Abidjan",
  });
}
function statusConfig(value: string) {
  const states: Record<string, [string, string, string]> = {
    initier: ["Initiée", "#6B7280", "#F3F4F6"],
    "commande initier": ["Initiée", "#6B7280", "#F3F4F6"],
    "prise en charge": ["Prise en charge", "#2196F3", "#EFF6FF"],
    valider: ["Validée", "#3F51B5", "#EEF2FF"], payer: ["Payée", "#B7791F", "#FFFBEB"],
    expedition: ["Expédiée", "#EA580C", "#FFF7ED"], "en expedition": ["Expédiée", "#EA580C", "#FFF7ED"],
    livraison: ["En livraison", "#0891B2", "#ECFEFF"], "en livraison": ["En livraison", "#0891B2", "#ECFEFF"],
    livrer: ["Livrée", "#16A34A", "#F0FDF4"],
  };
  const key = normalize(value || "");
  const retour = key.startsWith("retour ");
  const config = states[retour ? key.slice(7) : key];
  return config ? { label: `${retour ? "Retour · " : ""}${config[0]}`, color: config[1], background: config[2] }
    : { label: value || "Non renseigné", color: "#6B7280", background: "#F3F4F6" };
}
function imageUrls(raw: unknown): string[] {
  let value = raw;
  if (typeof value === "string") {
    try { value = JSON.parse(value); } catch { value = [value]; }
  }
  const list: unknown[] = Array.isArray(value) ? value : value ? [value] : [];
  return [...new Set(list.map((item) => {
    if (typeof item === "string") return item.trim();
    if (item && typeof item === "object") {
      const obj = item as Record<string, unknown>;
      return typeof obj.secure_url === "string" ? obj.secure_url : typeof obj.url === "string" ? obj.url : "";
    }
    return "";
  }).filter((url) => /^(https?:\/\/|\/)/i.test(url)))];
}
function errorLabel(error: unknown) {
  const e = error as { response?: { data?: { message?: unknown } } };
  const message = e?.response?.data?.message;
  return typeof message === "string" ? message : "Impossible de charger la commande. Réessayez.";
}
function ProductImage({ src, alt }: { src?: string; alt: string }) {
  const [failed, setFailed] = useState(false);
  return src && !failed ? <img src={src} alt={alt} onError={() => setFailed(true)} />
    : <div className="rso-placeholder"><Package size={42} /><span>Image indisponible</span></div>;
}

export default function ReadSingleOrder() {
  const params = useParams<{ commande_id: string; uid: string }>();
  const commandeId = (params.commande_id || params.uid || "").trim();
  const navigate = useNavigate();
  const [commande, setCommande] = useState<Commande | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [selectedImage, setSelectedImage] = useState(0);
  useEffect(() => {
    let active = true;
    setCommande(null); setError(""); setSelectedImage(0);
    if (!commandeId) { setLoading(false); setError("Le numéro de commande est absent de l’adresse."); return; }
    setLoading(true);
    const load = async () => {
      try {
        const response = await GetSingleCommande({ commande_id: commandeId });
        if (!active) return;
        const data = response.data as { status?: string; commande?: Commande; message?: string };
        if (data.status !== "success" || !data.commande?.commande_id) setError(data.message || "Commande introuvable.");
        else setCommande(data.commande);
      } catch (err: unknown) { if (active) setError(errorLabel(err)); }
      finally { if (active) setLoading(false); }
    };
    void load();
    return () => { active = false; };
  }, [commandeId, reload]);
  const images = imageUrls(commande?.images);
  const status = statusConfig(commande?.statut || "");
  const mode = normalize(commande?.option_envoie || "");
  const maritime = mode === "maritime";
  const aerien = ["aerien", "aerienne"].includes(mode);

  return <div className="rso-page">
    <style>{styles}</style>
    <header className="rso-header">
      <div className="rso-heading">
        <button type="button" className="rso-icon-button" onClick={() => navigate(-1)} aria-label="Retour"><ArrowLeft size={20} /></button>
        <span className="rso-header-icon"><ShoppingCart size={23} /></span>
        <div><h1>Détail de la commande</h1><p>Informations et suivi du dossier</p></div>
      </div>
      <button type="button" className="rso-button" disabled={loading || !commandeId} onClick={() => setReload((n) => n + 1)}><RefreshCw size={17} className={loading ? "rso-spin" : ""} />Actualiser</button>
    </header>
    <main className="rso-main" aria-busy={loading}>
      {loading ? <div className="rso-state" role="status"><RefreshCw className="rso-spin" size={30} /><h2>Chargement de la commande…</h2></div>
        : error ? <div className="rso-state" role="alert"><AlertTriangle size={38} /><h2>Commande indisponible</h2><p>{error}</p>{commandeId && <button type="button" className="rso-button" onClick={() => setReload((n) => n + 1)}>Réessayer</button>}</div>
        : commande && <>
          <section className="rso-overview" aria-label="Résumé de la commande">
            <div><span className="rso-eyebrow">DOSSIER DE COMMANDE</span><h2>#{commande.commande_id}</h2></div>
            <dl className="rso-summary">
              <div className="rso-summary-item">
                <dt>Statut de la commande</dt>
                <dd><span className="rso-badge" style={{ color: status.color, background: status.background }}><span className="rso-dot" />{status.label}</span></dd>
              </div>
              <div className="rso-summary-item">
                <dt><CalendarDays size={15} aria-hidden="true" />Date de paiement</dt>
                <dd className="rso-payment-date">{formatDate(commande.payment_date)}</dd>
              </div>
            </dl>
          </section>
          <div className="rso-grid">
            <section className="rso-card">
              <h3><Package size={19} />Produit commandé</h3>
              <div className="rso-product-body">
                <div className="rso-gallery">
                  <div className="rso-main-image"><ProductImage key={images[selectedImage] || "empty"} src={images[selectedImage]} alt={commande.nom || "Produit commandé"} /></div>
                  {images.length > 1 && <div className="rso-thumbnails" aria-label="Images du produit">{images.map((src, i) => <button type="button" key={src} aria-label={`Afficher l’image ${i + 1}`} aria-pressed={i === selectedImage} className={i === selectedImage ? "rso-selected" : ""} onClick={() => setSelectedImage(i)}><ProductImage src={src} alt={`Vue ${i + 1}`} /></button>)}</div>}
                </div>
                <div className="rso-product-info"><span className="rso-eyebrow">ARTICLE</span><h2>{commande.nom || "Produit sans nom"}</h2><dl className="rso-facts"><div><dt>Quantité commandée</dt><dd>{commande.quantite}</dd></div><div><dt>Montant des produits</dt><dd className="rso-price">{money(commande.prix_total)}</dd></div></dl></div>
              </div>
            </section>
            <section className="rso-card">
              <h3><CalendarDays size={19} />Informations de commande</h3>
              <dl className="rso-facts rso-padded"><div><dt>Création</dt><dd>{formatDate(commande.created_date)}</dd></div><div><dt>Dernière mise à jour</dt><dd>{formatDate(commande.updated_date)}</dd></div><div><dt>Transport choisi</dt><dd>{maritime ? "Maritime" : aerien ? "Aérien" : commande.option_envoie || "Non sélectionné"}</dd></div><div><dt>Coût du transport choisi</dt><dd>{maritime ? money(commande.cout_envoie_maritime) : aerien ? money(commande.cout_envoie_aérienne) : "Non renseigné"}</dd></div></dl>
            </section>
            <section className="rso-card"><h3><FileText size={19} />Détails convenus</h3><p className="rso-details">{commande.details?.trim() || "Aucun détail supplémentaire renseigné."}</p></section>
            <section className="rso-card"><h3><Tag size={19} />Code promotionnel du compte</h3><dl className="rso-facts rso-padded"><div><dt>Code</dt><dd>{commande.code_promo || "Aucun code"}</dd></div>{commande.code_promo && <div><dt>État</dt><dd>{commande.status_code_promo === "utiliser" ? "Utilisé" : commande.status_code_promo === "non-utiliser" ? "Non utilisé" : commande.status_code_promo || "Non renseigné"}</dd></div>}</dl><p className="rso-note">Le code est celui du compte client. Aucune réduction n’est recalculée sur cette page.</p></section>
          </div>
          <section className="rso-card rso-shipping-section"><h3><Ship size={19} />Options d’expédition</h3><div className="rso-shipping-grid">
            {[
              { key: "maritime", title: "Transport maritime", Icon: Ship, cost: commande.cout_envoie_maritime, delay: commande.temps_envoie_maritime, selected: maritime },
              { key: "aerien", title: "Transport aérien", Icon: Plane, cost: commande.cout_envoie_aérienne, delay: commande.temps_envoie_aérienne, selected: aerien },
            ].map(({ key, title, Icon, cost, delay, selected }) => <article className={`rso-shipping ${selected ? "rso-chosen" : ""}`} key={key}><div className="rso-shipping-title"><Icon size={23} /><h4>{title}</h4>{selected && <span className="rso-choice"><CheckCircle2 size={14} />Choisi</span>}</div><dl className="rso-facts"><div><dt>Coût renseigné</dt><dd>{money(cost)}</dd></div><div><dt>Délai annoncé</dt><dd>{delay?.trim() || "Non renseigné"}</dd></div></dl></article>)}
          </div></section>
        </>}
    </main>
  </div>;
}

const styles = `
.rso-page{min-height:100vh;background:#F5F7F9;color:#111827;font-family:Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.rso-page *{box-sizing:border-box}.rso-page button{font:inherit;cursor:pointer}.rso-page button:focus-visible{outline:3px solid #00878a;outline-offset:3px}.rso-page button:disabled{opacity:.5;cursor:not-allowed}
.rso-header{background:white;border-bottom:1px solid #E7EBEE;padding:18px 32px;display:flex;justify-content:space-between;align-items:center;gap:16px}.rso-heading{display:flex;align-items:center;gap:13px;min-width:0}.rso-header h1{font-size:21px;margin:0;font-weight:750}.rso-header p{font-size:13px;color:#6b7280;margin:5px 0 0}
.rso-icon-button,.rso-header-icon{width:42px;height:42px;border-radius:11px;display:flex;align-items:center;justify-content:center;flex-shrink:0}.rso-icon-button{background:#fff;border:1px solid #e2e6e9;color:#4b5563}.rso-header-icon{color:#00A4A6;background:#EAF9F9}.rso-button{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:42px;border:1px solid #dce6e8;border-radius:10px;background:#fff;color:#087b7d;padding:10px 15px;font-size:13px;font-weight:650;flex-shrink:0}.rso-button:hover,.rso-icon-button:hover{background:#ecfafa;border-color:#00A4A6}
.rso-main{max-width:1240px;margin:auto;padding:28px 32px 56px}.rso-overview{display:flex;align-items:center;justify-content:space-between;gap:18px;margin-bottom:24px}.rso-eyebrow{font-size:11px;color:#788392;font-weight:750;letter-spacing:1.3px}.rso-overview h2{font-size:24px;margin:8px 0 0;overflow-wrap:anywhere}.rso-badge{display:inline-flex;align-items:center;gap:8px;padding:9px 13px;border-radius:99px;font-weight:700;font-size:13px;flex-shrink:0}.rso-dot{height:7px;width:7px;border-radius:50%;background:currentColor}
.rso-summary{display:flex;align-items:center;flex-wrap:wrap;gap:18px 28px;margin:0;padding:16px 20px;background:#fff;border:1px solid #e7ebee;border-radius:14px;max-width:100%}.rso-summary-item{min-width:0}.rso-summary dt{display:flex;align-items:center;gap:6px;font-size:12px;color:#6b7280;margin-bottom:8px}.rso-summary dd{margin:0}.rso-summary .rso-payment-date{font-size:14px;font-weight:650;color:#1f2937;line-height:1.5;overflow-wrap:anywhere}.rso-overview{flex-wrap:wrap}.rso-badge{max-width:100%;overflow-wrap:anywhere}
@media(max-width:560px){.rso-summary{width:100%;align-items:flex-start;flex-direction:column;padding:16px;gap:16px}.rso-summary-item{width:100%}}
.rso-grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:20px}.rso-card{background:#fff;border:1px solid #e7ebee;border-radius:16px;box-shadow:0 3px 16px #142d3b04;min-width:0;overflow:hidden}.rso-card h3{display:flex;align-items:center;gap:10px;margin:0;padding:20px 22px;border-bottom:1px solid #eff2f4;font-size:15px}.rso-card h3 svg{color:#00A4A6;flex-shrink:0}
.rso-product-body{padding:22px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:22px}.rso-main-image{aspect-ratio:1;background:#f8fafb;border:1px solid #edf0f2;border-radius:12px;overflow:hidden}.rso-main-image img,.rso-thumbnails img{width:100%;height:100%;object-fit:contain;display:block}.rso-placeholder{height:100%;min-height:60px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px;color:#8793a2;font-size:12px;text-align:center}.rso-thumbnails{display:flex;gap:8px;margin-top:10px;overflow-x:auto;padding:4px}.rso-thumbnails button{padding:3px;width:52px;height:52px;flex-shrink:0;border:1px solid #e5e7eb;border-radius:8px;background:white;overflow:hidden}.rso-thumbnails .rso-selected{border:2px solid #00A4A6}.rso-thumbnails .rso-placeholder span{display:none}.rso-thumbnails .rso-placeholder{min-height:0}.rso-thumbnails svg{width:20px;height:20px}
.rso-product-info h2{font-size:21px;line-height:1.4;margin:8px 0 16px;overflow-wrap:anywhere}.rso-facts{margin:0}.rso-facts>div{padding:12px 0;border-bottom:1px solid #f0f2f5}.rso-facts>div:last-child{border-bottom:0}.rso-facts dt{font-size:12px;color:#788392;margin-bottom:6px}.rso-facts dd{margin:0;font-size:14px;font-weight:600;line-height:1.5;overflow-wrap:anywhere;white-space:pre-wrap}.rso-facts .rso-price{font-size:22px;color:#008c8e}.rso-padded{padding:8px 22px 18px}.rso-details{margin:0;padding:22px;font-size:14px;line-height:1.8;white-space:pre-wrap;overflow-wrap:anywhere}.rso-note{font-size:12px;color:#788392;line-height:1.6;margin:0;padding:0 22px 20px}
.rso-shipping-section{margin-top:20px}.rso-shipping-grid{padding:22px;display:grid;grid-template-columns:1fr 1fr;gap:18px}.rso-shipping{border:1px solid #e5e9ed;border-radius:12px;padding:18px;min-width:0}.rso-chosen{border-color:#00A4A6;background:#F2FCFC}.rso-shipping-title{display:flex;align-items:center;gap:10px;flex-wrap:wrap;color:#008c8e}.rso-shipping h4{font-size:14px;margin:0;color:#1f2937}.rso-choice{display:inline-flex;align-items:center;gap:5px;font-size:11px;margin-left:auto;font-weight:700}.rso-state{min-height:360px;display:flex;align-items:center;justify-content:center;flex-direction:column;text-align:center;gap:16px;color:#008c8e;padding:24px}.rso-state h2{font-size:20px;color:#1f2937;margin:0}.rso-state p{color:#6b7280;margin:0;max-width:480px}.rso-spin{animation:rso-spin 1s linear infinite}@keyframes rso-spin{to{transform:rotate(360deg)}}
@media(max-width:900px){.rso-grid{grid-template-columns:1fr}.rso-header,.rso-main{padding-left:20px;padding-right:20px}}
@media(max-width:560px){.rso-header{flex-wrap:wrap;padding:16px}.rso-header h1{font-size:17px}.rso-header p{font-size:11px}.rso-header-icon{display:none}.rso-main{padding:22px 14px 40px}.rso-overview{align-items:flex-start;flex-direction:column;gap:12px}.rso-overview h2{font-size:20px}.rso-product-body,.rso-shipping-grid{grid-template-columns:1fr;padding:16px}.rso-gallery{max-width:320px;width:100%;margin:auto}.rso-card h3{padding:17px}.rso-padded{padding:6px 17px 16px}.rso-details{padding:17px}.rso-note{padding:0 17px 17px}}
@media(prefers-reduced-motion:reduce){.rso-spin{animation:none}}
`;
