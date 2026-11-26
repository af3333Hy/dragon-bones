#include <TDColorSpace>
uniform float uBumpScale;
uniform float uAlphaFront;
uniform float uShadowStrength;
uniform vec3 uShadowColor;
uniform vec3 uBaseColor;
uniform float uMetallic;
uniform float uRoughness;
uniform float uSpecularLevel;
uniform float uAmbientOcclusion;
uniform sampler2D sNormalMap;
uniform sampler2D sBaseColorMap;

in Vertex
{
	vec4 color;
	mat3 tangentToWorld;
	vec3 worldSpacePos;
	vec2 texCoord0_Tex;
	flat int cameraIndex;
} iVert;

// Output variable for the color
layout(location = 0) out vec4 oFragColor[TD_NUM_COLOR_BUFFERS];
void main()
{
	// This allows things such as order independent transparency
	// and Dual-Paraboloid rendering to work properly
	TDCheckDiscard();

	// This will hold the combined color value of all light sources
	vec3 lightingColor = vec3(0.0, 0.0, 0.0);
	vec3 diffuseSum = vec3(0.0, 0.0, 0.0);
	vec3 specularSum = vec3(0.0, 0.0, 0.0);

	vec2 texCoord0_Tex = iVert.texCoord0_Tex.st;
	vec4 normalMap = texture(sNormalMap, texCoord0_Tex.st);
	vec3 worldSpaceNorm = iVert.tangentToWorld[2];
	vec3 norm = (2.0 * (normalMap.xyz - 0.5)).xyz;
	norm.xy = norm.xy * uBumpScale;
	norm = iVert.tangentToWorld * norm;
	vec3 normal = normalize(norm);
	vec3 viewVec = normalize(uTDMats[iVert.cameraIndex].camInverse[3].xyz - iVert.worldSpacePos.xyz );

	vec4 color = TDPixelColor(iVert.color);


	// Alpha Calculation
	float alpha = uAlphaFront;


	vec3 baseColor = uBaseColor.rgb;

	// 0.08 is the value for dielectric specular that
	// Substance Designer uses for it's top-end.
	float specularLevel = 0.08 * uSpecularLevel;
	float metallic = uMetallic;

	float roughness = uRoughness;

	float ambientOcclusion = uAmbientOcclusion;

	vec4 finalBaseColor = vec4(baseColor.rgb * alpha, alpha) * color;

 	vec4 baseColorMap = texture(sBaseColorMap, texCoord0_Tex.st);
	finalBaseColor *= baseColorMap;


	// A roughness of exactly 0 is not allowed
	roughness = max(roughness, 0.0001);

	vec3 pbrDiffuseColor = finalBaseColor.rgb * (1.0 - metallic);
	vec3 pbrSpecularColor = mix(vec3(specularLevel), finalBaseColor.rgb, metallic);

	alpha = finalBaseColor.a;
	// Flip the normals on backfaces
	// On most GPUs this function just return gl_FrontFacing.
	// However, some Intel GPUs on macOS have broken gl_FrontFacing behavior.
	// When one of those GPUs is detected, an alternative way
	// of determing front-facing is done using the position
	// and normal for this pixel.
	if (!TDFrontFacing(iVert.worldSpacePos.xyz, worldSpaceNorm.xyz))
	{
		normal = -normal;
	}

	// Your shader will be recompiled based on the number
	// of lights in your scene, so this continues to work
	// even if you change your lighting setup after the shader
	// has been exported from the Phong MAT
	for (int i = 0; i < TD_NUM_LIGHTS; i++)
	{
		TDPBRResult res;
		res = TDLightingPBR(
							i,
							pbrDiffuseColor,
							pbrSpecularColor,
							iVert.worldSpacePos.xyz,
							normal,
							uShadowStrength, uShadowColor,
							viewVec,
							roughness);
		diffuseSum += res.diffuse;
		specularSum += res.specular;
	}

	// Environment lights
	for (int i = 0; i < TD_NUM_ENV_LIGHTS; i++)
	{
		TDPBRResult res;
		res = TDEnvLightingPBR(
					i,
					pbrDiffuseColor,
					pbrSpecularColor,
					normal,
					viewVec,
					roughness,
					ambientOcclusion);
		diffuseSum += res.diffuse;
		specularSum += res.specular;
	}
	// Final Diffuse Contribution
	vec3 finalDiffuse = diffuseSum;
	lightingColor += finalDiffuse;

	// Final Specular Contribution
	vec3 finalSpecular = vec3(0.0);
	finalSpecular += specularSum;

	lightingColor += finalSpecular;

	vec4 finalColor = vec4(lightingColor, alpha);

	// Apply fog, this does nothing if fog is disabled
	finalColor = TDFog(finalColor, iVert.worldSpacePos.xyz, iVert.cameraIndex);

	// Dithering, does nothing if dithering is disabled
	finalColor = TDDither(finalColor);

	// Vulkan removed the implicit alpha test, so we need to apply
	// it manually here. This function does nothing if alpha test is disabled.
	TDAlphaTest(finalColor.a);

	{
		vec4 outVal = finalColor;
		// For cases where we are outputting directly to the Window (such as node viewers)
		// we need to convert to the window's color space.
		outVal = TDConvertColorSpace(outVal);
		oFragColor[0] = TDOutputSwizzle(outVal);
	}

	// TD_NUM_COLOR_BUFFERS will be set to the number of color buffers
	// active in the render. By default we want to output zero to every
	// buffer except the first one.
	for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
	{
		oFragColor[i] = vec4(0.0);
	}
}
