// STAND-IN. The full table is made from the game's paint list by launcher/materialsdata.py make (see SETUP.md). This one holds only the paints that modded_bodies.cpp names itself.
// Color order = kZonePaints. Column 0 = the paint kZonePaints has; 0 = this color has no such finish.
#pragma once
#include <cstdint>
constexpr const char* kFinishNames[] = {"Standard", "Solid", "Metallic", "Matte"};
constexpr int kFinishN = 4;
constexpr uint32_t kFinishKinds[18][4] = {
    {0x2a13d29a, 0, 0, 0xf39c13cb},   // Black
    {0x9f719151, 0, 0, 0},   // Dark gray
    {0xa95fc669, 0, 0, 0},   // Silver
    {0x19d9aba6, 0, 0, 0},   // Chrome
    {0xa97ae068, 0, 0, 0},   // White
    {0xa93503bd, 0, 0, 0},   // Red
    {0x2eac1bca, 0, 0, 0},   // Dark red
    {0x74d3e942, 0, 0, 0},   // Orange
    {0x23572607, 0, 0, 0},   // Yellow
    {0xff6b5507, 0, 0, 0},   // Lime green
    {0x8eb40a0a, 0, 0, 0},   // Dark green
    {0x22e39407, 0, 0, 0},   // Light blue
    {0xd4a7b41b, 0, 0, 0},   // Blue
    {0x7f02b5ff, 0, 0, 0},   // Dark blue
    {0x4ec91249, 0, 0, 0},   // Purple
    {0x48fd1864, 0, 0, 0},   // Pink
    {0x99fd08d1, 0, 0, 0},   // Gold
    {0xe4e77c8b, 0, 0, 0},   // Turquoise
};
