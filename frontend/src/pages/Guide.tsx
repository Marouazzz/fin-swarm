import { Link } from "react-router-dom";
import { Card, PageHead } from "../components/ui";

const DECISIONS = [
  {
    name: "Valider",
    when: "Le rapport est rassurant, ou le client confirme le paiement.",
    effect: "Le paiement est accepté et classé comme fausse alerte.",
  },
  {
    name: "Vérifier avec le client",
    when: "Vous avez un doute. C'est le bon choix pour un risque moyen.",
    effect: "Le paiement reste en attente. Appelez le client, puis revenez valider ou bloquer.",
  },
  {
    name: "Bloquer",
    when: "Le client ne reconnaît pas le paiement, ou le risque est élevé ou critique.",
    effect: "Le paiement est refusé et classé comme fraude.",
  },
];

const PAGES = [
  { to: "/", name: "Tableau de bord", use: "Les chiffres importants et les derniers paiements." },
  { to: "/alerts", name: "Alertes", use: "Votre page de tous les jours : les paiements suspects à traiter." },
  { to: "/transactions", name: "Transactions", use: "Retrouver un paiement par son numéro ou par un compte, voir son analyse et lancer une enquête." },
  { to: "/analytics", name: "Analyses", use: "La fraude dans le temps, les types les plus risqués et la qualité des règles." },
  { to: "/history", name: "Historique", use: "Revoir les décisions déjà prises et l'argent bloqué." },
  { to: "/simulator", name: "Simulateur", use: "S'entraîner avec un faux paiement. Il est enregistré dans la base comme les autres." },
];

const STEPS = [
  { name: "Paiement", text: "Le client envoie un paiement." },
  { name: "Contrôle automatique", text: "Règles, habitudes du client et modèle GNN." },
  { name: "Alerte", text: "Un paiement suspect est mis en attente." },
  { name: "Enquête des agents", text: "Ils cherchent des preuves et écrivent un rapport." },
  { name: "Votre décision", text: "Vous validez, vérifiez ou bloquez." },
];

/** Mode d'emploi pour les responsables d'agence. */
export default function Guide() {
  return (
    <>
      <PageHead title="Guide" text="Pour les responsables d'agence : traiter une alerte, du début à la fin." />
      <div className="guidepage main">
        <Card title="Comment un paiement est contrôlé">
          <ol className="flow">
            {STEPS.map((s) => (
              <li key={s.name}>
                <b>{s.name}</b>
                {s.text}
              </li>
            ))}
          </ol>
        </Card>

        <section>
          <h2>Traiter une alerte en 4 étapes</h2>
          <ol className="guide">
            <li>
              <b>1. Ouvrez les alertes</b>
              La plus suspecte est en haut de la liste. Cliquez sur « Ouvrir ».
            </li>
            <li>
              <b>2. Lisez le dossier</b>
              Regardez pourquoi le paiement est en attente, puis comparez avec les habitudes du client.
            </li>
            <li>
              <b>3. Attendez le rapport</b>
              Les agents enquêtent tout seuls. Le rapport donne le risque, les raisons et une suggestion.
            </li>
            <li>
              <b>4. Décidez</b>
              Écrivez la raison, puis choisissez. Les agents conseillent, mais c'est vous qui décidez.
            </li>
          </ol>
        </section>

        <section>
          <h2>Quelle décision prendre ?</h2>
          <div className="card card--flush tablewrap">
            <table className="table table--text">
              <thead>
                <tr>
                  <th scope="col">Bouton</th>
                  <th scope="col">Quand le choisir</th>
                  <th scope="col">Ce qui se passe</th>
                </tr>
              </thead>
              <tbody>
                {DECISIONS.map((d) => (
                  <tr key={d.name}>
                    <th scope="row">{d.name}</th>
                    <td>{d.when}</td>
                    <td>{d.effect}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="small muted">« Valider » et « Bloquer » sont définitifs : l'alerte est fermée.</p>
        </section>

        <section>
          <h2>Où trouver quoi</h2>
          <div className="card card--flush tablewrap">
            <table className="table table--text">
              <tbody>
                {PAGES.map((p) => (
                  <tr key={p.to}>
                    <th scope="row">
                      <Link to={p.to}>{p.name}</Link>
                    </th>
                    <td>{p.use}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </>
  );
}
