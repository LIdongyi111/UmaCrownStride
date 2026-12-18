#pragma once

#include <string>

struct WeightConfig
{
  static bool loaded;

  // Multipliers on GameConstants::FiveStatusFinalScore[i] (speed, stamina, power, guts, wisdom)
  static double fiveStatusWeight[5];

  // Optional target display stats (0 = disabled). Above 1200 uses in-game display value (e.g. 1600).
  static int fiveStatusTarget[5];

  // Penalty per missing display-stat point below fiveStatusTarget[i].
  static double fiveStatusBelowTargetPenalty[5];

  // Multiplier applied to Game::getSkillScore() (1.0 = unchanged).
  static double skillScoreScale;

  // Optional override for ptScoreRate when > 0 (-1.0 = keep game.ptScoreRate).
  static double ptScoreRateOverride;

  // Extra score bonus when !uaf_haveLose (full UAF win sweep).
  static double uafAllWinBonus;

  // Extra score bonus per UAF win count for [blue, red, yellow].
  static double uafWinPerColorBonus[3];

  static void resetDefaults();
  static bool load(const std::string& path);
};
