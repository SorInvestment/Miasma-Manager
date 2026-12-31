// The sun's shadows. The room stands still, so its shadows are drawn once and kept.
// Each frame, only the small patches around things that move are drawn again.
import * as T from 'three';

// Outside its picture of the room, the sun is always blocked by the roof.
T.ShaderChunk.shadowmap_pars_fragment = T.ShaderChunk.shadowmap_pars_fragment.replace('float shadow = 1.0;', 'float shadow = 0.0;');

export class Shadows {
  /** kit.movers: [{ meshes, center, radius }], everything that moves enough to need a new shadow. */
  constructor(renderer, kit) {
    const { sun } = kit;
    Object.assign(this, { renderer, kit, sun, count: -1 });
    this.movers = kit.movers.map(({ meshes, center, radius }) => {
      const scene = new T.Scene();
      scene.children = meshes;
      scene.matrixWorldAutoUpdate = false;
      scene.overrideMaterial = new T.MeshDepthMaterial({ depthPacking: T.RGBADepthPacking, side: T.BackSide });
      meshes.forEach((mesh) => (mesh.castShadow = false));
      return { scene, center, radius, before: null };
    });
    const { x, y } = sun.shadow.mapSize;
    this.kept = new T.WebGLRenderTarget(x, y, { minFilter: T.NearestFilter, magFilter: T.NearestFilter, depthBuffer: false });
    this.tiny = new T.WebGLRenderTarget(1, 1);
    this.flat = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.copy = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({
      uniforms: { map: { value: null } }, depthFunc: T.AlwaysDepth, blending: T.NoBlending,
      vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: `#include <packing>
        varying vec2 at; uniform sampler2D map;
        void main() { gl_FragColor = texture2D(map, at); gl_FragDepth = unpackRGBAToDepth(gl_FragColor); }`,
    }));
    this.copy.frustumCulled = false;
  }

  put(from, to) {
    this.copy.material.uniforms.map.value = from.texture;
    this.renderer.setRenderTarget(to);
    this.renderer.render(this.copy, this.flat);
  }

  draw(scene, cam) {
    const { renderer, kit, sun, kept } = this;
    // People sit down and prizes appear on the shelf. Then the room's shadows are drawn again.
    const count = [...kit.agents.map((agent) => agent.g), ...Object.values(kit.trophies)].filter((thing) => thing.visible).length;
    if (count !== this.count) {
      this.count = count;
      // A plant in front of the camera is hidden, but its shadow stays.
      const hidden = kit.plants.filter((plant) => !plant.visible);
      hidden.forEach((plant) => (plant.visible = true));
      renderer.shadowMap.needsUpdate = true;
      renderer.setRenderTarget(this.tiny);
      renderer.render(scene, cam);
      hidden.forEach((plant) => (plant.visible = false));
      this.put(sun.shadow.map, kept);
      this.movers.forEach((mover) => (mover.before = null));
    }
    const { map, camera } = sun.shadow, { width, height } = map, across = width / (camera.right - camera.left);
    const patches = this.movers.map(({ center, radius }) => {
      const { x, y } = center.clone().applyMatrix4(camera.matrixWorldInverse), r = Math.ceil(radius * across) + 2;
      return new T.Vector4(Math.round((x - camera.left) * across) - r, Math.round((y - camera.bottom) * across) - r, 2 * r, 2 * r);
    });
    map.scissorTest = true;
    this.movers.forEach((mover, i) => {
      // Wipe the shadow where it was and where it will be.
      for (const patch of [mover.before, patches[i]]) {
        if (!patch) continue;
        map.scissor.copy(patch);
        this.put(kept, map);
      }
      mover.before = patches[i];
    });
    this.movers.forEach(({ scene: moving }, i) => {
      map.scissor.copy(patches[i]);
      renderer.setRenderTarget(map);
      renderer.render(moving, camera);
    });
    map.scissorTest = false;
    map.scissor.set(0, 0, width, height);
  }
}
