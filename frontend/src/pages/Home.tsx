import { Link } from "react-router-dom";
import { api } from "../api/platform";
import { HeroArt } from "../components/art";
import { useAsync } from "../hooks/useAsync";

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
  { to: "/alerts", name: "Alertes", use: "Votre page de tous les jours : les paiements suspects à traiter." },
  { to: "/transactions", name: "Transactions", use: "Retrouver un paiement par son numéro ou par un compte, et lancer une enquête." },
  { to: "/history", name: "Historique", use: "Revoir les décisions déjà prises et l'argent bloqué." },
  { to: "/simulator", name: "Simulateur", use: "S'entraîner avec un faux paiement. Il est enregistré dans la base comme les autres." },
];

/** Accueil : ce qu'il y a à faire maintenant, et le guide pour les responsables d'agence. */
export default function Home() {
  const stats = useAsync(() => api.stats());
  const s = stats.data;
  const todo = !s
    ? "Les agents analysent chaque paiement suspect et vous préparent un rapport. Vous prenez la décision."
    : s.toReview + s.waitingClient === 0
      ? "Aucune alerte à traiter pour le moment."
      : `À traiter : ${s.toReview}. En attente d'un client : ${s.waitingClient}.`;

  return (
    <>
      <section className="hero">
        <div className="hero__text">
          <h1>Protégez les paiements de votre agence</h1>
          <p>{todo}</p>
          <Link to="/alerts" className="btn btn--primary">
            Voir les alertes
          </Link>
        </div>
        <HeroArt />
      </section>

      <div className="home main">
        <section>
          <h2>Traiter une alerte en 4 étapes</h2>
          <p className="muted">Guide pour les responsables d'agence.</p>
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
            <table className="table">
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
            <table className="table">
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
