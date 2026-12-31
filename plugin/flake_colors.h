// STAND-IN. The full table (color of each factory finish) was made from the game's paint data and is not shared. Without it "Same as the body" on a car with a factory finish takes the paint slot's color.
#pragma once
#include <cstdint>
struct FlakeColor { uint32_t item; uint8_t r, g, b; };
constexpr FlakeColor kFlakeColors[] = {{0xffffffff, 0, 0, 0}};   // no real item has this number
