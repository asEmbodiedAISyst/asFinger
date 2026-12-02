// The editor's guide: the same seven steps are read in the large panel (GuidePanel) and walked through in the
// interactive guide (GuideTour), which shows one step at a time and goes on when the step is done.
// `body`  what the large panel says about the step (one paragraph per entry; an entry that is a list becomes bullets)
// `task`  the one line the interactive guide shows under the step name
// `map`   the areas of the layout sketch that the large panel highlights for this step
// `done`  what finishes the step in the interactive guide (see Editor.tsx for where each event comes from);
//         without it the step has a "Next" button only
import type { Txt } from '../i18n';

export type GuideEvent = 'pick' | 'select' | 'orbit' | 'zoom' | 'solo' | 'edit' | 'export' | 'copy' | 'issue';
export type MapArea = 'config' | 'view' | 'bar' | 'inspect' | 'params' | 'export' | 'guide';

export interface GuideStep {
  id: 'intro' | 'areas' | 'select' | 'view' | 'params' | 'export' | 'share';
  part: 'overview' | 'basics';
  name: Txt;
  task: Txt;
  body: (Txt | Txt[])[];
  map: MapArea[];
  done?: GuideEvent[];
}

export const GUIDE: GuideStep[] = [
  {
    id: 'intro', part: 'overview', map: [],
    name: { en: 'What the editor does', zh: '编辑器能做什么' },
    task: { en: 'Read what the editor is for, then go on.', zh: '先了解编辑器的用途，然后继续。' },
    body: [
      { en: 'Configure a push-rod tool for a robot arm or a human hand: the carrier, the mount adapter, the pusher, the tip and the phone that is the wrist camera.',
        zh: '为机械臂或人手配置一套推杆工具：载体、安装转接件、推杆、末端，以及用作腕部相机的手机。' },
      { en: 'After each change the editor solves the model again in your browser. It places the phone so that the main camera looks at the tool centre point (TCP) and runs the checks.',
        zh: '每次修改后，编辑器都在浏览器里重新求解模型：自动摆好手机，让主摄看向工具中心点（TCP），并运行检查。' },
      { en: 'Export the result as a config file and STL files. Print the STL directly, or build the config with the asfinger package into STL, a MuJoCo model for simulation and a preview.',
        zh: '结果可以导出为配置文件和 STL：STL 可直接切片打印；配置文件可以交给 asfinger 程序生成 STL、MuJoCo 仿真模型和预览，也可以在 Fusion 插件里继续编辑。' },
    ],
  },
  {
    id: 'areas', part: 'overview', map: ['config', 'view', 'inspect'],
    name: { en: 'The three areas', zh: '界面的三个区域' },
    task: { en: 'The highlighted areas are Config, View and Inspect.', zh: '高亮的三块分别是 Config、View 和 Inspect。' },
    body: [
      [
        { en: 'Config (left): one button per group. A click opens the cards of that group.', zh: 'Config 配置区（左侧）：每个组件组一个按钮，点开后显示可选的卡片。' },
        { en: 'View (centre): the 3D preview. The bar at the top says what is selected.', zh: 'View 预览区（中间）：3D 预览，顶部一栏显示当前选了什么。' },
        { en: 'Inspect (right): information, the pusher parameters and the export buttons. Open it with "Parameters & info".', zh: 'Inspect 查看区（右侧）：组件信息、推杆参数和导出按钮，点「参数与信息」打开。' },
      ],
    ],
  },
  {
    id: 'select', part: 'basics', map: ['config'], done: ['pick', 'select'],
    name: { en: 'Select the components', zh: '选择组件' },
    task: { en: 'Open each group on the left, one after another.', zh: '在左侧依次点开每一组。' },
    body: [
      { en: 'Click the groups on the left one after another: Carrier, Mount adapter, Pusher, Tip and Camera. Pick the card you need in each; the selected card has a blue frame.',
        zh: '在左侧依次点开 载体、安装转接件、推杆、末端、相机，每组选一张需要的卡片，选中的卡片带蓝框。' },
      { en: 'The groups depend on each other: a carrier brings its usual mount adapter, and a card that does not fit the current selection is greyed out.',
        zh: '各组之间有依赖：选载体会同时选上它常用的转接件；与当前选择不匹配的卡片会变灰。' },
    ],
  },
  {
    id: 'view', part: 'basics', map: ['view', 'bar'], done: ['orbit', 'zoom', 'solo'],
    name: { en: 'Look at the result', zh: '在中间查看结果' },
    task: { en: 'Drag or scroll in the View, or click a part in the top bar.', zh: '在预览区拖动或滚动，或点顶部栏里的一个部件。' },
    body: [
      { en: 'The View shows the full assembly and turns to the group you are configuring.', zh: '预览区始终显示整体装配，并转向你正在配置的那一组。' },
      [
        { en: 'Drag to orbit, right-drag to pan, scroll to zoom. "View" at the bottom resets the camera.', zh: '左键拖动旋转，右键拖动平移，滚轮缩放；底部的「视角」按钮恢复初始视角。' },
        { en: '"Dimensions" at the bottom marks the rod length and the rod tilt in the view.', zh: '底部的「尺寸标注」在视图里标出杆长和杆倾角。' },
        { en: 'A part in the top bar shows that part alone. Click it again, or "Full assembly", to go back.', zh: '点顶部栏里的一个部件只看这个部件；再点一次或点「整体预览」回到整体。' },
        { en: 'A solid drawn in red overlaps another part and has to be fixed before the STL export.', zh: '显示为红色的实体与其它零件有干涉，需要先解决才能导出 STL。' },
      ],
    ],
  },
  {
    id: 'params', part: 'basics', map: ['params'], done: ['edit'],
    name: { en: 'Tune the pusher in Inspect', zh: '在 Inspect 调节推杆参数' },
    task: { en: 'Open "Parameters & info" and change a value.', zh: '打开「参数与信息」，改一个参数。' },
    body: [
      { en: 'Open "Parameters & info" on the right. The basic pusher parameters come first: the rod length and the rod tilt. While you point at one of them, the View shows it as a dimension. The phone mount angle below them is solved and read-only: the phone turns so that its support reaches the beam while the camera looks at the TCP. The mounting angle (the carrier gives its default), the TCP position in the image and the lens to TCP distance usually keep their defaults; they are under "Advanced".',
        zh: '点右侧的「参数与信息」。基本参数排在前面：杆长和杆倾角。鼠标指着其中一个时，预览区会把它标成尺寸。下面的手机安装面角度是求解出来的，只读：手机会转到让支撑条接上竖梁、同时相机看向 TCP 的角度。安装转角（默认值由载体给出）、TCP 在画面中的位置和镜头到 TCP 距离一般用默认值，放在「高级」里。' },
      { en: 'Drag a slider or type a value; the model updates at once. Tick "Advanced" for the other values. Values that another group decides are read-only. "Reset" returns to the defaults.',
        zh: '拖动滑块或直接输入数值，模型会立即更新。勾选「高级」显示其它参数；由其它组决定的参数只读。「恢复默认」回到默认值。' },
    ],
  },
  {
    id: 'export', part: 'basics', map: ['export'], done: ['export'],
    name: { en: 'Export', zh: '导出' },
    task: { en: 'Export a file at the bottom of Inspect.', zh: '在 Inspect 底部导出一个文件。' },
    body: [
      { en: 'The export buttons are at the bottom of Inspect:', zh: '导出按钮在 Inspect 的最下方：' },
      [
        { en: 'Print STL: the pusher and the phone holder as one body, ready to slice. The mounting face is on z = 0.', zh: '打印件 STL：推杆和手机支架合成一体，可直接切片打印，安装面在 z = 0。' },
        { en: 'Config JSON: your selection, parameters and solved frames. `asfinger build` turns it into STL, a MuJoCo model (MJCF) for simulation and a preview; the Fusion add-in opens it as a CAD design.',
          zh: '配置 JSON：你的选择、参数和求解好的坐标系。用 `asfinger build` 可以生成 STL、MuJoCo 仿真模型（MJCF）和预览；Fusion 插件可以把它打开成 CAD 设计。' },
        { en: 'Part STL: one part alone, in its own frame.', zh: '单件 STL：单个零件，在它自己的坐标系里。' },
      ],
      { en: 'While a check fails, only the config can be exported.', zh: '有检查未通过时只能导出配置文件。' },
    ],
  },
  {
    id: 'share', part: 'basics', map: ['guide'], done: ['copy', 'issue'],
    name: { en: 'Explore and share', zh: '自由探索与分享' },
    task: { en: 'Copy the link or report an issue, then finish.', zh: '复制链接或反馈问题，然后完成。' },
    body: [
      { en: 'That is all. Try other carriers, pushers and phones; your choices stay in this browser.', zh: '基本流程就是这些。接下来可以自由尝试其它载体、推杆和手机，你的选择只保存在本浏览器里。' },
      { en: 'If the editor is useful to you, copy the link and share it.', zh: '如果觉得好用，可以复制链接分享给别人。' },
      { en: 'Found a problem or have an idea? Open an issue on GitHub.', zh: '遇到问题或有建议，欢迎到 GitHub 提 issue 反馈。' },
    ],
  },
];
