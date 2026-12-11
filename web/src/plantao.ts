// Plantão ao vivo: busca o plantao.json de novo a cada minuto e redesenha só o que mudou.
import { Contador, desenharQuadro, quadroSoMetro } from "./capitulos/agora";
import type { PlacarDoMandato } from "./capitulos/placar";
import type { Semana } from "./capitulos/semana";
import { carregarPlantao } from "./dados";
import type { Operador, Plantao } from "./tipos";

export interface Partes { operador: Operador | null; placar: PlacarDoMandato; semana: Semana }

export class PlantaoAoVivo {
  private versao = "";
  private emCurso: Promise<void> | null = null;
  private readonly contador = new Contador();
  private readonly partes: Partes;
  private readonly buscar: () => Promise<Plantao | null>;

  /** `buscar` troca a fonte do plantão (num teste, por exemplo). */
  constructor(partes: Partes, buscar: () => Promise<Plantao | null> = carregarPlantao) {
    this.partes = partes;
    this.buscar = buscar;
  }

  /** Uma atualização por vez: chamada durante outra espera a mesma. */
  atualizar(): Promise<void> {
    this.emCurso ??= this.ciclo().finally(() => { this.emCurso = null; });
    return this.emCurso;
  }

  /** Atualiza a cada intervalo enquanto a aba está à vista, e logo que ela volta. Devolve a função que para. */
  vigiar(intervaloMs = 60_000): () => void {
    const seVisivel = () => { if (!document.hidden) void this.atualizar(); };
    const timer = window.setInterval(seVisivel, intervaloMs);
    document.addEventListener("visibilitychange", seVisivel);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", seVisivel);
    };
  }

  private async ciclo(): Promise<void> {
    const { operador, placar, semana } = this.partes;
    const p = await this.buscar();
    if (!p) {
      if (!this.versao) { this.contador.desenhar(null, operador); void quadroSoMetro(); }
      return;
    }
    // o contador vê a idade do dado: redesenha mesmo sem versão nova
    this.contador.desenhar(p, operador);
    if (p.atualizado === this.versao) return;
    this.versao = p.atualizado;
    placar.desenhar(undefined, p.placar ? { ...p.placar, atualizado: p.atualizado } : undefined);
    if (p.status.length) desenharQuadro(p.status, p.atualizado); else void quadroSoMetro();
    semana.desenhar(p);
  }
}
