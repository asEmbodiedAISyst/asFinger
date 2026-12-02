// How the pusher parameters are presented. Parameters not listed here still appear under "Other".
// `advanced` = hidden until "Advanced" is ticked: the panel starts with the two values most people change, the rod
// length and the rod tilt, and uses the config values for the rest. The mounting angle is advanced too: the carrier
// gives its default, so that the phone is on top on every arm.
// `owner` = which group decides the value (then it is read-only in the pusher panel, in section 'owned').
// Carrier-owned values (the hole pattern of the pusher base) become editable when the carrier is "Custom flange".
// `derived` = computed from other parameters by its expression in the config; shown read-only in its own section.
import type { Txt } from '../i18n';

export interface ParamMeta {
  label: Txt; unit?: string; min?: number; max?: number; step?: number; hint?: Txt;
  section: SectionId; owner?: 'carrier' | 'adapter' | 'camera' | 'tip'; advanced?: boolean; slider?: boolean; derived?: boolean;
}

export type SectionId = 'install' | 'rod' | 'flange' | 'aim' | 'link' | 'mount' | 'owned' | 'other';
export const SECTIONS: { id: SectionId; title: Txt }[] = [
  { id: 'install', title: { en: 'Mounting on the flange', zh: '在法兰上的安装' } },
  { id: 'rod', title: { en: 'Rod', zh: '推杆' } },
  { id: 'flange', title: { en: 'Base hole pattern (custom flange)', zh: '底座孔位（自定义法兰）' } },
  { id: 'aim', title: { en: 'Camera looks at the TCP (solved)', zh: '相机看向 TCP（求解）' } },
  { id: 'link', title: { en: 'Connectors', zh: '连接件' } },
  { id: 'mount', title: { en: 'Phone mount', zh: '手机安装' } },
  { id: 'owned', title: { en: 'Set by other groups', zh: '由其它组决定' } },
  { id: 'other', title: { en: 'Other', zh: '其它' } },
];

export const PARAMS: Record<string, ParamMeta> = {
  mount_rot: { label: { en: 'Mounting angle', zh: '安装转角' }, unit: '°', min: -180, max: 180, step: 1, section: 'install', slider: true, advanced: true, hint: { en: 'Turn of the pusher about the flange axis: from +X of the robot flange to the side the rod leans to. The default comes from the carrier, so that every arm carries the phone on top. The holes in the base stay on the flange pattern. With the universal flange they turn with the pusher instead.', zh: '推杆绕法兰轴线转过的角度：从机械臂法兰的 +X 到杆倾斜的那一侧。默认值由载体给出，让每种机械臂装上后都是手机在上。底座上的孔始终对着法兰孔位。选了通用法兰时，孔跟着推杆一起转。' } },
  key_L: { label: { en: 'Hex key clearance', zh: '内六角扳手净空' }, unit: 'mm', min: 5, max: 60, step: 1, section: 'install', advanced: true, hint: { en: 'Free height needed above each screw head for the short arm of an L-key (checked, blocks export)', zh: '每个螺钉头上方要留给 L 形扳手短边的高度（做检查，不满足不能导出）' } },
  key_d: { label: { en: 'Key / driver diameter', zh: '扳手 / 螺丝刀直径' }, unit: 'mm', min: 2, max: 12, step: 0.5, section: 'install', advanced: true },
  driver_L: { label: { en: 'Straight driver length', zh: '直螺丝刀长度' }, unit: 'mm', min: 30, max: 250, step: 5, section: 'install', advanced: true, hint: { en: 'Screws a straight driver of this length cannot reach are reported as a note only', zh: '这个长度的直螺丝刀够不到的螺钉只作提示' } },

  rod_L: { label: { en: 'Rod length', zh: '杆长' }, unit: 'mm', min: 80, max: 260, step: 0.5, section: 'rod', slider: true },
  rod_D: { label: { en: 'Rod diameter', zh: '杆径' }, unit: 'mm', min: 8, max: 25, step: 0.5, section: 'rod', slider: true, advanced: true, hint: { en: 'The ball tip radius follows (= diameter / 2)', zh: '球头半径跟着变（= 杆径 / 2）' } },
  rod_w: { label: { en: 'Rod width', zh: '杆宽' }, unit: 'mm', min: 6, max: 25, step: 0.5, section: 'rod', slider: true, advanced: true, hint: { en: 'Side of the square rod', zh: '方杆的边长' } },
  bar_w: { label: { en: 'Bar width', zh: '杆宽' }, unit: 'mm', min: 14, max: 30, step: 0.5, section: 'rod', slider: true, advanced: true, hint: { en: 'Across the Pad bar (the width of the finger pad; the e-skin is 20 wide)', zh: '指腹推杆横向的宽度（也是指腹的宽度；电子皮肤宽 20）' } },
  bar_t: { label: { en: 'Bar thickness', zh: '杆厚' }, unit: 'mm', min: 14, max: 30, step: 0.5, section: 'rod', slider: true, advanced: true, hint: { en: 'Pad bar, in the plane of the tilt', zh: '指腹推杆在倾斜平面内的厚度' } },
  rod_tilt: { label: { en: 'Rod tilt', zh: '杆倾角' }, unit: '°', min: 0, max: 60, step: 0.5, section: 'rod', slider: true, hint: { en: 'Relative to the flange axis', zh: '相对法兰轴线' } },
  rod_x: { label: { en: 'Rod root offset', zh: '杆根偏移' }, unit: 'mm', section: 'rod', advanced: true, derived: true, hint: { en: 'Distance along X from the base centre to the rod root on the tool face. It follows the tilt, so that the rod axis always passes through the centre of the base mounting face (F_mount).', zh: '在工具侧端面上，杆根中心到底座中心沿 X 的距离。它随杆倾角变化，让杆轴始终经过底座安装面的中心（F_mount）。' } },
  tcp_ang: { label: { en: 'TCP position on the tip arc', zh: 'TCP 在指尖圆弧上的位置' }, unit: '°', min: 0, max: 90, step: 1, section: 'rod', advanced: true, hint: { en: 'Pad: from the tangent point on the underside (0) to the end face (90); 45 = middle of the arc', zh: '指腹推杆：从下侧面的切点（0）到端面（90）；45 = 圆弧中点' } },
  tcp_s: { label: { en: 'TCP along the bar', zh: 'TCP 沿杆方向的位置' }, unit: 'mm', section: 'rod', advanced: true, derived: true, hint: { en: 'From the tool face; follows the rod length', zh: '从工具侧端面量起；跟着杆长变化' } },
  tcp_v: { label: { en: 'TCP across the bar', zh: 'TCP 垂直于杆的偏移' }, unit: 'mm', section: 'rod', advanced: true, derived: true },

  v_n: { label: { en: 'TCP vertical position in the image', zh: 'TCP 在画面中的纵向位置' }, min: -0.9, max: 0.9, step: 0.001, section: 'aim', slider: true, advanced: true, hint: { en: '−1 bottom edge, 0 centre, +1 top edge; golden ratio = −0.236', zh: '-1 底边，0 中心，+1 顶边；黄金分割 = -0.236' } },
  distance: { label: { en: 'Lens to TCP distance', zh: '镜头到 TCP 距离' }, unit: 'mm', min: 60, max: 320, step: 0.5, section: 'aim', slider: true, advanced: true, hint: { en: 'Keep it above the minimum focus distance', zh: '不要小于最近对焦距离' } },

  beam_w: { label: { en: 'Beam width', zh: '横梁宽度' }, unit: 'mm', min: 6, max: 20, step: 0.5, section: 'link', advanced: true },
  spine_w: { label: { en: 'Spine width', zh: '支撑条宽度' }, unit: 'mm', min: 15, max: 60, step: 0.5, section: 'link', advanced: true },
  plate_t: { label: { en: 'Plate thickness', zh: '板厚' }, unit: 'mm', min: 5, max: 16, step: 0.5, section: 'link', advanced: true },
  spine_L: { label: { en: 'Spine length', zh: '支撑条长度' }, unit: 'mm', min: 10, max: 150, step: 0.5, section: 'link', slider: true, advanced: true, hint: { en: 'Along the support plane, from the MagSafe centre to the joint with the beam (J_foot). Fixed: the phone angle and the beam height are solved so that the spine ends on the beam.', zh: '沿支撑板方向，从 MagSafe 中心量到和竖梁的连接点（J_foot）。这个长度固定，手机角度和竖梁高度据此求解，让支撑条正好接在竖梁上。' } },
  spine_top: { label: { en: 'Spine start', zh: '支撑条起点' }, unit: 'mm', min: -60, max: 0, step: 0.5, section: 'link', advanced: true },
  spine_overlap: { label: { en: 'Spine overlap into the clip and the beam', zh: '支撑条伸入卡扣和竖梁' }, unit: 'mm', min: 0.1, max: 3, step: 0.1, section: 'link', advanced: true },
  spine_back: { label: { en: 'Reinforce the holder joint', zh: '加固支撑板连接处' }, min: 0, max: 1, step: 1, section: 'link', advanced: true, hint: { en: '1 = continue the spine up the back of the holder into the X ribs, so the thin back plate at the joint is not bent; 0 = old butt joint', zh: '1 = 支撑条沿支撑板背面延伸到十字加强筋上，连接处不再只靠几毫米的背板受力；0 = 旧的对接方式' } },
  spine_back_to: { label: { en: 'Reinforcement tip (X-rib crossing)', zh: '加固端点（十字筋交叉点）' }, unit: 'mm', min: -30, max: 30, step: 0.05, section: 'link', advanced: true, hint: { en: 'Along the holder plate from the MagSafe centre; the V end of the reinforcement points here', zh: '沿支撑板、从 MagSafe 中心量起；加固部分的 V 形尖端在这里' } },
  spine_back_ang: { label: { en: 'X-rib arm angle', zh: '十字筋臂角度' }, unit: '°', min: 10, max: 80, step: 0.1, section: 'link', advanced: true, hint: { en: 'Angle between each lower arm of the X ribs and the spine; the reinforcement is cut along both arms', zh: '十字筋下方两条臂与支撑条轴线的夹角；加固部分沿这两条臂切成 V 形' } },
  spine_back_w: { label: { en: 'Reinforcement width', zh: '加固宽度' }, unit: 'mm', min: 10, max: 60, step: 0.5, section: 'link', advanced: true },
  holder_back_z: { label: { en: 'Holder plate back face', zh: '支撑板背面位置' }, unit: 'mm', min: -10, max: 0, step: 0.1, section: 'link', advanced: true, hint: { en: 'Depth of the back face of the holder plate below the mount surface (from the holder model)', zh: '支撑板背面在安装面以下的深度（由支架模型决定）' } },
  beam_x: { label: { en: 'Beam X position', zh: '横梁 X 位置' }, unit: 'mm', min: -15, max: 25, step: 0.5, section: 'link', advanced: true },
  beam_y_in: { label: { en: 'Beam start Y', zh: '横梁起点 Y' }, unit: 'mm', min: -25, max: 20, step: 0.5, section: 'link', advanced: true, hint: { en: 'F_tool y where the beam starts; −15.5 = just behind the two flange screws on that side', zh: '横梁起点在 F_tool 里的 y；−15.5 = 刚好在那一侧两颗法兰螺钉后面' } },
  beam_web_t: { label: { en: 'Web thickness', zh: '腹板厚度' }, unit: 'mm', min: 0, max: 7.5, step: 0.5, section: 'link', advanced: true, hint: { en: 'Web between the beam and the rod root; it passes between two flange screws, so 6 is about the most that fits', zh: '横梁和杆根之间的腹板；它从两颗法兰螺钉之间穿过，6 差不多是能放下的最大值' } },
  beam_web_h: { label: { en: 'Web height', zh: '腹板高度' }, unit: 'mm', min: 0, max: 40, step: 0.5, section: 'link', advanced: true },
  beam_web_to: { label: { en: 'Web end Y', zh: '腹板终点 Y' }, unit: 'mm', min: -20, max: 20, step: 0.5, section: 'link', advanced: true },

  back_to_mount: { label: { en: 'Phone back to mount plate', zh: '手机背面到支撑板' }, unit: 'mm', min: 0, max: 10, step: 0.1, section: 'mount', advanced: true, hint: { en: 'Case thickness + clearance', zh: '手机壳厚度 + 间隙' } },

  base_R: { label: { en: 'Base radius', zh: '底座半径' }, unit: 'mm', min: 10, max: 60, step: 0.1, section: 'flange', owner: 'carrier' },
  base_t: { label: { en: 'Base thickness', zh: '底座厚度' }, unit: 'mm', min: 6, max: 16, step: 0.5, section: 'link', advanced: true },
  hole_pcd: { label: { en: 'Screw PCD', zh: '螺钉节圆' }, unit: 'mm', min: 10, max: 100, step: 0.01, section: 'flange', owner: 'carrier', hint: { en: 'Diameter of the circle through the 4 screw holes', zh: '4 个螺钉孔所在圆的直径' } },
  hole_rot: { label: { en: 'Hole pattern angle', zh: '孔位角度' }, unit: '°', min: -180, max: 180, step: 0.5, section: 'flange', owner: 'carrier', hint: { en: 'First hole, measured from +X of the robot flange frame', zh: '第一个孔相对机械臂法兰坐标系 +X 的角度' } },
  hole_ang2: { label: { en: 'Angle to the second hole', zh: '到第二个孔的夹角' }, unit: '°', min: 10, max: 170, step: 0.5, section: 'flange', owner: 'carrier', hint: { en: '90 = square pattern; the other two holes are opposite', zh: '90 = 正方形排布；另外两个孔在对面' } },
  hole_d: { label: { en: 'Screw hole', zh: '螺钉孔径' }, unit: 'mm', min: 1, max: 12, step: 0.1, section: 'flange', owner: 'carrier' },
  cbore_d: { label: { en: 'Counterbore diameter', zh: '沉孔直径' }, unit: 'mm', min: 2, max: 20, step: 0.1, section: 'flange', owner: 'carrier' },
  cbore_depth: { label: { en: 'Counterbore depth', zh: '沉孔深度' }, unit: 'mm', min: 0, max: 12, step: 0.1, section: 'flange', owner: 'carrier' },
  screw_head_d: { label: { en: 'Screw head diameter', zh: '螺钉头直径' }, unit: 'mm', min: 2, max: 20, step: 0.1, section: 'flange', owner: 'carrier', advanced: true },
  screw_head_h: { label: { en: 'Screw head height', zh: '螺钉头高度' }, unit: 'mm', min: 1, max: 12, step: 0.1, section: 'flange', owner: 'carrier', advanced: true },
  relief_h: { label: { en: 'Relief depth', zh: '让位深度' }, unit: 'mm', min: 0, max: 5, step: 0.1, section: 'flange', owner: 'carrier', advanced: true, hint: { en: 'Pocket in the base face for things that stand proud of the flange (0 = none)', zh: '底座安装面上给法兰端面凸出物留的让位（0 = 不留）' } },
  relief_c_d: { label: { en: 'Relief: centre diameter', zh: '让位：中心直径' }, unit: 'mm', section: 'flange', owner: 'carrier', advanced: true },
  relief_p_d: { label: { en: 'Relief: pin diameter', zh: '让位：销直径' }, unit: 'mm', section: 'flange', owner: 'carrier', advanced: true },
  relief_p_r: { label: { en: 'Relief: pin circle radius', zh: '让位：销所在半径' }, unit: 'mm', section: 'flange', owner: 'carrier', advanced: true },
  relief_p_rot: { label: { en: 'Relief: first pin angle', zh: '让位：第一个销角度' }, unit: '°', section: 'flange', owner: 'carrier', advanced: true },
  adapter_h: { label: { en: 'Adapter height', zh: '转接件高度' }, unit: 'mm', section: 'owned', owner: 'adapter', hint: { en: 'Robot flange face to pusher base face', zh: '机械臂法兰面到推杆底座安装面' } },
  mount_screws: { label: { en: 'Base screws', zh: '底座螺钉方式' }, section: 'owned', owner: 'adapter', hint: { en: '0 = none (cup printed in), 1 = from the adapter side into blind holes, 2 = from the tool side through counterbored holes', zh: '0 = 没有（杯形一体打印），1 = 从转接件一侧拧进盲孔，2 = 从工具一侧穿过沉孔' } },
  ring: { label: { en: 'Ring of M6 holes', zh: '外圈 M6 孔' }, section: 'owned', owner: 'adapter', hint: { en: '1 = the universal base: seven Ø6.6 holes on Ø50 for an ISO 9409-1-50 flange, besides the four holes above. They turn with the pusher.', zh: '1 = 通用法兰底座：除了上面 4 个孔，Ø50 上还有 7 个 Ø6.6 的孔，用来装 ISO 9409-1-50 法兰。这些孔跟着推杆转。' } },
  ring_pcd: { label: { en: 'Ring PCD', zh: '外圈节圆' }, unit: 'mm', section: 'owned', owner: 'adapter', advanced: true },
  ring_hole_d: { label: { en: 'Ring screw hole', zh: '外圈螺钉孔径' }, unit: 'mm', section: 'owned', owner: 'adapter', advanced: true },
  ring_cbore_d: { label: { en: 'Ring counterbore diameter', zh: '外圈沉孔直径' }, unit: 'mm', section: 'owned', owner: 'adapter', advanced: true },
  ring_cbore_depth: { label: { en: 'Ring counterbore depth', zh: '外圈沉孔深度' }, unit: 'mm', section: 'owned', owner: 'adapter', advanced: true },
  ring_head_d: { label: { en: 'Ring screw head diameter', zh: '外圈螺钉头直径' }, unit: 'mm', section: 'owned', owner: 'adapter', advanced: true },
  ring_head_h: { label: { en: 'Ring screw head height', zh: '外圈螺钉头高度' }, unit: 'mm', section: 'owned', owner: 'adapter', advanced: true },
  hole_len: { label: { en: 'Hole length (derived)', zh: '孔长（推导）' }, unit: 'mm', section: 'owned', owner: 'adapter' },
  hole_depth: { label: { en: 'Blind hole depth', zh: '盲孔深度' }, unit: 'mm', section: 'owned', owner: 'adapter' },
  phone_W: { label: { en: 'Phone width', zh: '手机宽' }, unit: 'mm', section: 'owned', owner: 'camera' },
  phone_L: { label: { en: 'Phone length', zh: '手机长' }, unit: 'mm', section: 'owned', owner: 'camera' },
  phone_t: { label: { en: 'Phone thickness', zh: '手机厚' }, unit: 'mm', section: 'owned', owner: 'camera' },
  lens_x: { label: { en: 'Main lens X', zh: '主摄 X' }, unit: 'mm', section: 'owned', owner: 'camera' },
  lens_y: { label: { en: 'Main lens Y', zh: '主摄 Y' }, unit: 'mm', section: 'owned', owner: 'camera' },
  bump_h: { label: { en: 'Camera glass height', zh: '镜头玻璃高度' }, unit: 'mm', section: 'owned', owner: 'camera', hint: { en: 'Rear camera cover glass above the back glass: camera plateau + lens glass', zh: '后摄镜头玻璃高出背面玻璃的高度：镜头平台 + 镜头玻璃' } },
  ring_D: { label: { en: 'Lens window diameter', zh: '镜头窗口直径' }, unit: 'mm', section: 'owned', owner: 'camera' },
  corner_r: { label: { en: 'Body corner radius (estimate)', zh: '机身圆角半径（估计值）' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  outline_x: { label: { en: 'Phone outline centre X', zh: '手机外形中心 X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  outline_y: { label: { en: 'Phone outline centre Y', zh: '手机外形中心 Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  uw_x: { label: { en: 'Ultra Wide X', zh: '超广角 X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  uw_y: { label: { en: 'Ultra Wide Y', zh: '超广角 Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  tele_x: { label: { en: 'Telephoto X', zh: '长焦 X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  tele_y: { label: { en: 'Telephoto Y', zh: '长焦 Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  front_x: { label: { en: 'Front camera X', zh: '前摄 X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  front_y: { label: { en: 'Front camera Y', zh: '前摄 Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  lidar_x: { label: { en: 'LiDAR X', zh: 'LiDAR X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  lidar_y: { label: { en: 'LiDAR Y', zh: 'LiDAR Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  flash_x: { label: { en: 'Flash X', zh: '闪光灯 X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  flash_y: { label: { en: 'Flash Y', zh: '闪光灯 Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  magsafe_x: { label: { en: 'MagSafe centre X', zh: 'MagSafe 圆心 X' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  magsafe_y: { label: { en: 'MagSafe centre Y', zh: 'MagSafe 圆心 Y' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  feq_tele: { label: { en: 'Telephoto equivalent focal length', zh: '长焦等效焦距' }, unit: 'mm', section: 'owned', owner: 'camera', advanced: true },
  feq: { label: { en: 'Equivalent focal length', zh: '等效焦距' }, unit: 'mm', section: 'owned', owner: 'camera' },
  tip_R: { label: { en: 'Tip radius', zh: '末端半径' }, unit: 'mm', section: 'owned', owner: 'tip', hint: { en: 'Round: the ball tip. Pad: the finger pad arc.', zh: '圆杆：球头。指腹推杆：指腹圆弧。' } },
  tip_split: { label: { en: 'Fingertip as a separate body', zh: '指尖单独成体' }, section: 'owned', owner: 'tip', hint: { en: '1 = the TPU tip (a second body for a second material), 0 = printed with the bar', zh: '1 = TPU 指尖（第二个实体，用第二种材料），0 = 和杆一起打印' } },
  rod_embed: { label: { en: 'Rod root embed depth', zh: '杆根埋入深度' }, unit: 'mm', section: 'other', advanced: true },
};

/** Sliders whose track shows where the model can be solved (see Model.intervals); each needs min and max. */
export const SLIDER_RANGES = ['rod_L', 'rod_tilt', 'distance', 'v_n', 'spine_L'];

/** Values the solver finds (not parameters of the config): shown read-only among the parameters. */
export interface SolvedMeta { key: string; label: Txt; unit: string; section: SectionId; advanced?: boolean; hint: Txt }
export const SOLVED: SolvedMeta[] = [
  { key: 'phone_flange_angle', label: { en: 'Phone mount angle', zh: '手机安装面角度' }, unit: '°', section: 'aim',
    hint: { en: 'Solved: angle between the optical axis and the flange axis at which the spine (spine_L) ends on the beam while the camera looks at the TCP', zh: '求解得到：光轴与法兰轴线的夹角。在这个角度下，相机看向 TCP，同时长度为 spine_L 的支撑条正好接在竖梁上' } },
  { key: 'beam_h', label: { en: 'Beam height', zh: '竖梁高度' }, unit: 'mm', section: 'link', advanced: true,
    hint: { en: 'Solved: height of the spine–beam joint (J_foot) above the tool face of the base', zh: '求解得到：支撑条和竖梁的连接点（J_foot）在底座工具侧端面以上的高度' } },
];

/** Presentation of a parameter; ones not listed fall back to "Other" (the gripper connector's own dimensions to the adapter). */
export function paramMeta(k: string): ParamMeta {
  return PARAMS[k] ?? (k.startsWith('cup_')
    ? { label: k, unit: k.endsWith('_rot') ? '°' : 'mm', section: 'owned', owner: 'adapter' }
    : { label: k, section: 'other', advanced: true });
}

/** Who may edit a parameter: nobody when a group owns it, except the carrier's flange values on a custom flange. */
export function isLocked(k: string, fixed: Record<string, unknown>, customFlange: boolean): boolean {
  const { owner, derived } = paramMeta(k);
  return k in fixed || !!derived || (!!owner && !(owner === 'carrier' && customFlange));
}
