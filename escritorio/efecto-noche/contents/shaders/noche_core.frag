#version 140

#include "colormanagement.glsl"
#include "saturation.glsl"

in vec2 texcoord0;
out vec4 fragColor;

uniform sampler2D sampler;
uniform vec4 modulation;
uniform float animationProgress;

// Por encima de la rodilla, la luz se comprime: el blanco se queda en tres cuartos y un texto oscuro ni se entera.
const float KNEE = 0.58;
const float SLOPE = 0.36;

void main()
{
    vec4 tex = texture(sampler, texcoord0);
    if (tex.a > 0.004) {
        vec3 color = tex.rgb / tex.a;
        float light = dot(color, vec3(0.2126, 0.7152, 0.0722));
        if (light > KNEE) {
            vec3 calm = color * ((KNEE + (light - KNEE) * SLOPE) / light) * vec3(1.0, 0.985, 0.94);
            tex.rgb = mix(color, calm, clamp(animationProgress, 0.0, 1.0)) * tex.a;
        }
    }
    tex = sourceEncodingToNitsInDestinationColorspace(tex);
    tex = adjustSaturation(tex);
    tex *= modulation;
    fragColor = nitsToDestinationEncoding(tex);
}
