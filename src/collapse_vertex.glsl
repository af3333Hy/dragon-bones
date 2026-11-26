uniform float uBumpScale;
uniform float uAlphaFront;
uniform float uShadowStrength;
uniform vec3 uShadowColor;
uniform vec3 uBaseColor;
uniform float uMetallic;
uniform float uRoughness;
uniform float uSpecularLevel;
uniform float uAmbientOcclusion;
out Vertex
{
	vec4 color;
	mat3 tangentToWorld;
	vec3 worldSpacePos;
	vec2 texCoord0_Tex;
	flat int cameraIndex;
} oVert;

// 整面塌的碎片:每片碎块怎么挪、怎么转,交给显卡算
// aPosA = 每片的 (x, y, z, 大小),aPosB = 每片的 (绕X, 绕Y, 绕Z) 角度;碎块编号存在贴图坐标的第三个数里
uniform samplerBuffer aPosA;
uniform samplerBuffer aPosB;
mat3 pieceRot(vec3 deg)
{
	vec3 r = radians(deg);
	float cx = cos(r.x), sx = sin(r.x), cy = cos(r.y), sy = sin(r.y), cz = cos(r.z), sz = sin(r.z);
	// 先绕 X 再绕 Y 再绕 Z(和 Blender 算出来的一致)
	return mat3(
		cy * cz, cy * sz, -sy,
		sx * sy * cz - cx * sz, sx * sy * sz + cx * cz, sx * cy,
		cx * sy * cz + sx * sz, cx * sy * sz - sx * cz, cx * cy);
}
void main()
{
	int pieceId = int(TDTexAttrib_Tex(0).z + 0.5);
	vec4 pA = texelFetch(aPosA, pieceId);
	mat3 pR = pieceRot(texelFetch(aPosB, pieceId).xyz);

	gl_PointSize = 2.0;
	{ // Avoid duplicate variable declarations
		vec3 curTexCoord = TDTexAttrib_Tex(0);
		vec3 texcoord = TDInstanceTexCoord(curTexCoord);
		oVert.texCoord0_Tex.st = texcoord.st;
	}
	vec3 pos = pR * (TDPos() * pA.w) + pA.xyz;      // 碎块自己的形状 → 转 → 挪到它此刻的位置
	vec3 normal = pR * TDNormal();                    // 朝向跟着一起转,受光才对
	// First deform the vertex and normal
	// TDDeform always returns values in world space
	vec4 worldSpacePos = TDDeform(pos);
	vec3 uvUnwrapCoord = TDInstanceTexCoord(TDUVUnwrapCoord());
	gl_Position = TDWorldToProj(worldSpacePos, uvUnwrapCoord);


	// This is here to ensure we only execute lighting etc. code
	// when we need it. If picking is active we don't need lighting, so
	// this entire block of code will be ommited from the compile.
	// The TD_PICKING_ACTIVE define will be set automatically when
	// picking is active.
#ifndef TD_PICKING_ACTIVE

	int cameraIndex = TDCameraIndex();
	oVert.cameraIndex = cameraIndex;
	oVert.worldSpacePos.xyz = worldSpacePos.xyz;
	oVert.color = TDInstanceColor(TDColor());
	vec3 worldSpaceNorm = normalize(TDDeformNorm(normal));

	vec4 tangent = TDAttrib_T();
	vec3 worldSpaceTangent = TDDeformNorm(pR * tangent.xyz);
	worldSpaceTangent.xyz = normalize(worldSpaceTangent.xyz);
	// Create the matrix that will convert vectors and positions from
	// tangent space to world space
	// tangent.w contains the handedness of the tangent
	// It will be used to flip the bi-normal if needed
	oVert.tangentToWorld = TDCreateTBNMatrix(worldSpaceNorm, worldSpaceTangent, tangent.w);

#else // TD_PICKING_ACTIVE

	// This will automatically write out the nessessary values
	// for this shader to work with picking.
	// See the documentation if you want to write custom values for picking.
	TDWritePickingValues();

#endif // TD_PICKING_ACTIVE
}
