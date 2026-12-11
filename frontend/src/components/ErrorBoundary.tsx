import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";

type Props = { children: ReactNode };
type State = { erreur: Error | null };

/**
 * Filet de sécurité : si une erreur d'affichage survient, on montre un écran
 * lisible avec un bouton de rechargement au lieu d'une page blanche.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { erreur: null };

  static getDerivedStateFromError(erreur: Error): State {
    return { erreur };
  }

  componentDidCatch(erreur: Error, infos: ErrorInfo) {
    console.error("MR CONTA — erreur d'affichage", erreur, infos.componentStack);
  }

  private recharger = () => {
    window.location.reload();
  };

  render() {
    if (this.state.erreur) {
      return (
        <div className="ecran-secours" role="alert">
          <div className="ecran-secours-boite">
            <h1>MR CONTA n'a pas pu s'afficher</h1>
            <p>
              Un incident est survenu dans votre navigateur. Vos données comptables ne sont pas
              affectées. Rechargez la page pour reprendre.
            </p>
            <p className="ecran-secours-detail">{this.state.erreur.message}</p>
            <div className="ecran-secours-actions">
              <button type="button" onClick={this.recharger}>
                Recharger MR CONTA
              </button>
              <a href="https://mr-conta.vercel.app/" rel="noreferrer">
                Ouvrir la page d'accueil
              </a>
            </div>
            <p className="ecran-secours-aide">
              Si vous êtes dans un navigateur intégré (WhatsApp, Instagram, Facebook), ouvrez le
              lien dans Safari ou Chrome : menu « Ouvrir dans le navigateur ».
            </p>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
