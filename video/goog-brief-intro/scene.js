// Goog Brief — 5s brand intro, built for Baku (headless Blender 5.3).
//
// Psychoscript (bpy-style JavaScript): D = bpy.data, C = bpy.context,
// bpy.ops take one options object. Written and rolled back atomically by Baku:
// a failed run leaves the previous scene untouched.
//
// Run via build.sh, or manually:
//   ba --session googbrief script scene.js --root "$PWD" \
//      --params '{"blend":"/abs/goog-brief-intro.blend"}'
//
// params: blend (save path, required for a keepsake .blend), width, height,
//         fps, samples, frames (total frames; 120 @24fps = 5 s).

import { Vector } from 'mathutils';

const P = params || {};
const WIDTH = P.width || 1920;
const HEIGHT = P.height || 1080;
const FPS = P.fps || 24;
const FRAMES = P.frames || 120;
const SAMPLES = P.samples || 32;

// ---------- helpers ----------

// sRGB 0-255 -> linear 0-1 (Principled sockets expect linear values)
const lin = (r, g, b) => [r, g, b].map((c) => Math.pow(c / 255, 2.2));

function makeMat(name, rgb, { roughness = 0.5, metallic = 0, emission = null, emissionStrength = 0 } = {}) {
  const m = D.materials.new(name);
  m.use_nodes = true;
  const bsdf = m.node_tree.nodes.get('Principled BSDF');
  bsdf.inputs.get('Base Color').default_value = [...lin(...rgb), 1];
  bsdf.inputs.get('Roughness').default_value = roughness;
  bsdf.inputs.get('Metallic').default_value = metallic;
  if (emission) {
    bsdf.inputs.get('Emission Color').default_value = [...lin(...emission), 1];
    bsdf.inputs.get('Emission Strength').default_value = emissionStrength;
  }
  return m;
}

function aim(ob, target) {
  ob.rotation_euler = Vector(target).sub(Vector(ob.location)).to_track_quat('-Z', 'Y').to_euler();
}

function key(ob, frame, loc, rot, scale) {
  if (loc) { ob.location = [...loc]; ob.keyframe_insert('location', { frame }); }
  if (rot) { ob.rotation_euler = [...rot]; ob.keyframe_insert('rotation_euler', { frame }); }
  if (scale) { ob.scale = [...scale]; ob.keyframe_insert('scale', { frame }); }
}

const clamp01 = (v) => Math.max(0, Math.min(1, v));
const smooth = (v) => { const t = clamp01(v); return t * t * (3 - 2 * t); };

// ---------- scene / render setup ----------

await ba.session.reset({ width: WIDTH, height: HEIGHT, fps: FPS });
const scene = C.scene;
scene.frame_start = 1;
scene.frame_end = FRAMES;
scene.render.engine = 'CYCLES';
scene.cycles.samples = SAMPLES;
scene.cycles.use_adaptive_sampling = true;
scene.cycles.adaptive_threshold = 0.04;
scene.cycles.adaptive_min_samples = 4;
scene.cycles.use_denoising = true;
scene.cycles.denoiser = 'OPENIMAGEDENOISE';
scene.cycles.max_bounces = 4;
scene.cycles.diffuse_bounces = 2;
scene.cycles.glossy_bounces = 2;
scene.cycles.transmission_bounces = 2;
scene.cycles.transparent_max_bounces = 0;
scene.cycles.volume_bounces = 0;
scene.cycles.caustics_reflective = false;
scene.cycles.caustics_refractive = false;
scene.cycles.device = 'CPU';
scene.render.use_motion_blur = true;
scene.render.motion_blur_shutter = 0.3;

// World: deep brand navy
const world = D.worlds.new('World');
world.use_nodes = true;
const bg = world.node_tree.nodes.get('Background');
bg.inputs.get('Color').default_value = [...lin(10, 20, 48), 1];
bg.inputs.get('Strength').default_value = 1.0;
scene.world = world;

// ---------- materials (site brand: navy #12264f, cream, orange #e8590c) ----------

const matGround = makeMat('Ground', [13, 22, 52], { roughness: 0.38 });
const matBackdrop = makeMat('Backdrop', [24, 40, 84], { roughness: 0.9 });
const matTitle = makeMat('TitleCream', [245, 240, 230], { roughness: 0.28, metallic: 0.25 });
const matAccent = makeMat('AccentOrange', [232, 89, 12], { roughness: 0.4, emission: [232, 89, 12], emissionStrength: 0.35 });
const matBall = makeMat('CricketBall', [196, 52, 14], { roughness: 0.35 });
const matSeam = makeMat('BallSeam', [245, 240, 230], { roughness: 0.5 });
const matRingGold = makeMat('RingGold', [245, 178, 49], { roughness: 0.25, metallic: 1.0 });
const matRingBlue = makeMat('RingBlue', [110, 150, 220], { roughness: 0.3, metallic: 1.0 });

// ---------- studio: ground + backdrop ----------

bpy.ops.mesh.primitive_plane_add({ size: 60, location: [0, 0, 0] });
const ground = C.object;
ground.name = 'Ground';
ground.data.materials.append(matGround);

bpy.ops.mesh.primitive_plane_add({ size: 36, location: [0, 5, 7] });
const backdrop = C.object;
backdrop.name = 'Backdrop';
backdrop.rotation_euler = [Math.PI / 2, 0, 0];
backdrop.scale = [1.8, 0.55, 1];
backdrop.data.materials.append(matBackdrop);

// ---------- title ----------

bpy.ops.object.text_add({ location: [0, 0, 0.7] });
const title = C.object;
title.name = 'Title_GoogBrief';
title.data.body = 'GOOG BRIEF';
title.data.size = 1.5;
title.data.extrude = 0.14;
title.data.bevel_depth = 0.015;
title.data.bevel_resolution = 1;
title.data.align_x = 'CENTER';
title.data.align_y = 'CENTER';
title.rotation_euler = [Math.PI / 2, 0, 0];
title.data.materials.append(matTitle);
// Rise + settle over frames 1-40, then hold for the logo end-card.
key(title, 1, [0, 0, 0.7], null, [0.92, 0.92, 0.92]);
key(title, 40, [0, 0, 2.3], null, [1, 1, 1]);
key(title, FRAMES, [0, 0, 2.3], null, [1, 1, 1]);

bpy.ops.object.text_add({ location: [0, 0.35, 0.55] });
const subtitle = C.object;
subtitle.name = 'Subtitle';
subtitle.data.body = 'BOLLYWOOD  |  CRICKET  |  CLAIM CHECKED';
subtitle.data.size = 0.3;
subtitle.data.extrude = 0.04;
subtitle.data.bevel_depth = 0.006;
subtitle.data.bevel_resolution = 1;
subtitle.data.align_x = 'CENTER';
subtitle.data.align_y = 'CENTER';
subtitle.rotation_euler = [Math.PI / 2, 0, 0];
subtitle.data.materials.append(matAccent);
key(subtitle, 30, [0, 0.35, 0.55]);
key(subtitle, 58, [0, 0, 1.12]);
key(subtitle, FRAMES, [0, 0, 1.12]);

// Orange underline bar that sweeps in under the subtitle.
bpy.ops.mesh.primitive_cube_add({ size: 1, location: [0, -0.35, 0.8] });
const bar = C.object;
bar.name = 'AccentBar';
bar.scale = [6.4, 0.05, 0.13];
bar.data.materials.append(matAccent);
key(bar, 56, null, null, [0.01, 0.05, 0.13]);
key(bar, 82, null, null, [6.4, 0.05, 0.13]);
key(bar, FRAMES, null, null, [6.4, 0.05, 0.13]);

// ---------- orbit rings (tumbling ellipses framing the title) ----------

function makeRing(name, radius, tube, mat) {
  bpy.ops.mesh.primitive_torus_add({
    major_radius: radius, minor_radius: tube,
    major_segments: 72, minor_segments: 12,
    location: [0, -1.0, 2.3],
  });
  const ring = C.object;
  ring.name = name;
  ring.data.shade_smooth();
  ring.data.materials.append(mat);
  return ring;
}

const ringGold = makeRing('RingGold', 6.2, 0.045, matRingGold);
key(ringGold, 1, null, [0.24, 0, -0.10]);
key(ringGold, FRAMES, null, [0.45, 0, 0.16]);

const ringBlue = makeRing('RingBlue', 6.7, 0.035, matRingBlue);
key(ringBlue, 1, null, [0.30, 0, 0.14]);
key(ringBlue, FRAMES, null, [0.16, 0, -0.12]);

// ---------- cricket ball: bounces in, rolls across, settles ----------

const BALL_R = 0.55;
const BALL_Y = -2.0;

bpy.ops.mesh.primitive_uv_sphere_add({ radius: BALL_R, location: [-6.2, BALL_Y, BALL_R], segments: 48, ring_count: 32 });
const ball = C.object;
ball.name = 'CricketBall';
ball.data.shade_smooth();
ball.data.materials.append(matBall);

bpy.ops.mesh.primitive_torus_add({
  major_radius: BALL_R, minor_radius: 0.028,
  major_segments: 48, minor_segments: 10,
  location: [-6.2, BALL_Y, BALL_R],
});
const seam = C.object;
seam.name = 'BallSeam';
seam.data.shade_smooth();
seam.data.materials.append(matSeam);

for (let f = 1; f <= FRAMES; f += 4) {
  const travel = smooth((f - 10) / 74);          // main crossing: frames 10-84
  const settle = smooth((f - 84) / 26);          // slow roll to park: 84-110
  const x = -6.2 + travel * 10.4 + settle * 0.2; // -6.2 -> 4.2 -> 4.4 (parked in frame)
  let z = BALL_R;
  if (f > 10 && f < 84) {
    const p = (f - 10) / 74;
    z = BALL_R + Math.abs(Math.sin(p * Math.PI * 3)) * (1.5 * (1 - p) + 0.15);
  }
  const rotY = -(x + 6.2) / BALL_R;              // rolling rotation
  key(ball, f, [x, BALL_Y, z], [0, rotY, 0]);
  key(seam, f, [x, BALL_Y, z], [1.15, rotY, 0.3]);
}

// ---------- lights ----------

function addLight(type, name, location, energy, color, size) {
  bpy.ops.object.light_add({ type, location });
  const li = C.object;
  li.name = name;
  li.data.energy = energy;
  li.data.color = [...color];
  if (size) li.data.size = size;
  aim(li, [0, 0, 1.8]);
  return li;
}

addLight('AREA', 'KeyLight', [-6, -7, 8], 2500, [1.0, 0.95, 0.88], 7);
addLight('AREA', 'FillLight', [6, -8, 3], 700, [0.75, 0.85, 1.0], 6);
addLight('POINT', 'RimLight', [7, 3.5, 5], 1500, [1.0, 0.35, 0.08]);

// ---------- camera: push-in, then hold ----------

bpy.ops.object.camera_add({ location: [5.5, -10.5, 3.4] });
const cam = C.object;
cam.name = 'Camera';
cam.data.lens = 40;
cam.data.clip_end = 120;
scene.camera = cam;

function keyCamera(frame, loc) {
  cam.location = [...loc];
  aim(cam, [0, 0, 2.0]);
  cam.keyframe_insert('location', { frame });
  cam.keyframe_insert('rotation_euler', { frame });
}
keyCamera(1, [5.5, -10.5, 3.4]);
keyCamera(48, [1.5, -12.8, 2.9]);
keyCamera(96, [0, -13.2, 2.7]);
keyCamera(FRAMES, [0, -13.2, 2.7]);

// ---------- save (after edits; build.sh renders stills encodes the MP4) ----------

let saved = null;
if (P.blend) saved = await ba.session.save({ path: P.blend });

scene.frame_set(1);
return {
  objects: Array.from(D.objects).map((o) => o.name),
  engine: scene.render.engine,
  samples: scene.cycles.samples,
  resolution: [WIDTH, HEIGHT],
  fps: FPS,
  frames: FRAMES,
  blend: saved ? saved.path : null,
};
