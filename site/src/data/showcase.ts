// Projects that users built with the finger (components/Home.astro, section "User showcase").
// So far they come from one place, the final project gallery of a course: `COURSE`. Course name, team numbers and
// project titles are written as on that gallery. `teams` lists the projects that ran with the finger on the arm;
// the gallery shows all eight projects of the course.
export interface Team { id: string; title: string; anchor: string }

export const COURSE = {
  code: 'ROB7103/8103',
  name: 'Embodied AI Systems',
  gallery: 'https://x.ancorasir.com/rob7103-8103/student/final-project-gallery',
  // the heading of the gallery that the button of the section opens
  entry: 'where-should-the-arm-move-next',
  teams: [
    { id: 'Team01', title: 'Vision-guided active tracking', anchor: 'team01-vision-guided-active-tracking' },
    { id: 'Team05', title: 'reBot Push-T', anchor: 'team05-rebot-push-t' },
    { id: 'Team08', title: 'Language-controlled pushing', anchor: 'team08-language-controlled-pushing' },
  ] as Team[],
};

export const galleryUrl = (anchor = '') => (anchor ? `${COURSE.gallery}#${anchor}` : COURSE.gallery);
