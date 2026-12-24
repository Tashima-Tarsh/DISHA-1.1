import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  resetKey?: string;
}

interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidUpdate(prevProps: Props) {
    if (prevProps.resetKey !== this.props.resetKey && this.state.error) {
      this.setState({ error: null });
    }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("DISHA view render error:", error, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="panel" role="alert">
          <div className="eyebrow">Workspace recovery</div>
          <h2>This view could not render</h2>
          <p className="fine">{this.state.error.message || "An unexpected rendering error occurred."}</p>
          <div className="head-actions" style={{ justifyContent: "flex-start", marginTop: 14 }}>
            <button type="button" className="btn primary" onClick={() => this.setState({ error: null })}>
              Retry view
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
