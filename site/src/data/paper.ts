// The paper shown on the landing page (components/Home.astro, section "Paper").
// Title, authors and abstract follow the arXiv version of the paper. While `arxiv` is empty the page shows a greyed
// arXiv button with "coming soon". When the preprint is public: set `arxiv` (the id only, e.g. '2701.01234') and `bibtex`.
// With an empty `title` the section shows only the "coming soon" line.
import type { Txt } from '../i18n';

export interface Author { name: string; url?: string; affil?: number[]; note?: string }
export interface Paper {
  title: string;
  authors: Author[];
  affiliations: string[];      // authors point at these with `affil` (1-based, as printed)
  venue: Txt;                  // e.g. 'arXiv preprint, 2027'
  arxiv: string;               // arXiv id; '' = not public yet
  pdf: string;                 // a direct PDF link, if it is not the arXiv one
  video: Txt;                  // a link to the long video per language (en: YouTube, zh: Bilibili); '' = no button
  abstract: string[];          // paragraphs
  bibtex: string;
}

export const PAPER: Paper = {
  title: 'asFinger: Harnessing Parametric Design for Robot Learning with A Simple Finger',
  authors: [
    { name: 'Jinqi Wei', affil: [1] },
    { name: 'Zhibin Li', affil: [1] },
    { name: 'Mohamad Halwani', affil: [1] },
    { name: 'Dunxing Zhang', affil: [1] },
    { name: 'Jia Pan', affil: [2] },
    { name: 'Fang Wan', affil: [3], note: '*' },
    { name: 'Chaoyang Song', affil: [1], note: '*' },
  ],
  affiliations: [
    'Mohamed bin Zayed University of Artificial Intelligence',
    'The University of Hong Kong',
    'Southern University of Science and Technology',
  ],
  venue: { en: 'Preprint, 2026 · * corresponding authors', zh: '预印本，2026 · * 通讯作者' },
  arxiv: '2612.26141',
  pdf: '',
  video: { en: '', zh: '' },
  // the abstract as in the paper (English on both pages)
  abstract: [
    'Robots are usually developed in a line, which we call Build-then-Learning: a mechanism is designed, it is fabricated, a simulation model of it is made by hand, and only then are policies learned. We propose Design-to-Learning (D2L). The system is designed once, as a parametric description. From this description we generate, within seconds, three consistent assets: a mesh that is both printed and simulated, an MJCF model for learning, and an editable CAD model with its full edit history for manufacturing. Learning and fabrication then run at the same time, and both send their results back to the description. The description, its generators, its rules and these feedback loops form a harness for the design: with an idea in hand, we design the system, specify the intent and build feedback loops, and the idea is tested within hours.',
    'We study D2L on the simplest end-effector, a finger with zero degrees of freedom that carries a phone as its camera and a high-density tactile skin on its tip; we call it asFinger. The same finger mounts on different robots and on a hand-held grip, so a person and a robot use the same tool. The camera of the finger was chosen by trained policies in simulation before anything was printed, and one operator recorded 590 real demonstrations of flipping a cube in 78 minutes. Policies trained on these demonstrations use the tactile skin during contact, when the finger hides the contact from its own camera: on the real arm, touch raises the share of successful flips from 54% to 64% and halves the attempts in which the finger misses the cube.',
  ],
  bibtex: `@misc{wei2026asfingerharnessingparametricdesign,
      title={asFinger: Harnessing Parametric Design for Robot Learning with A Simple Finger},
      author={Jinqi Wei and Zhibin Li and Mohamad Halwani and Dunxing Zhang and Jia Pan and Fang Wan and Chaoyang Song},
      year={2026},
      eprint={2612.26141},
      archivePrefix={arXiv},
      primaryClass={cs.RO},
      url={https://arxiv.org/abs/2612.26141},
}`,
};

export const arxivUrl = (p: Paper) => (p.arxiv ? `https://arxiv.org/abs/${p.arxiv}` : '');
export const paperPdfUrl = (p: Paper) => p.pdf || (p.arxiv ? `https://arxiv.org/pdf/${p.arxiv}` : '');
