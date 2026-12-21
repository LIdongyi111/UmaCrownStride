#include <algorithm>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <vector>

#include "../External/json.hpp"
#include "../Game/Game.h"
#include "../GameDatabase/GameConfig.h"
#include "../GameDatabase/GameDatabase.h"
#include "../GameDatabase/WeightConfig.h"
#include "../NeuralNet/Evaluator.h"
#include "../NeuralNet/Model.h"
#include "../Search/Search.h"
#include "MainCommands.h"

using namespace std;
using json = nlohmann::json;

namespace {

struct BenchConfig {
  string modelPath = "./db/model.onnx";
  string weightConfigPath = "./weightConfig.json";
  string mode = "nosearch";  // "nosearch" or "search"
  int umaId = 106803;
  int umaStars = 3;
  vector<int> cards = {301884, 301784, 301614, 301734, 301574, 301874};
  vector<int> zhongmaBlue = {2, 2, 2, 0, 0};
  vector<int> zhongmaBonus = {10, 10, 30, 0, 10, 70};
  int totalGames = 256;
  int searchN = 1024;
  int maxDepth = 16;
  int searchGroupSize = 1024;
  double searchCpuct = 1.0;
  double radicalFactor = 3.0;
  int eventStrength = 20;
  int threadNum = 4;
  int batchSize = 256;
  uint64_t seed = 20261221;
  string outputJson = "./bench_result.json";
};

BenchConfig loadBenchConfig(const string& path) {
  BenchConfig cfg;
  ifstream ifs(path);
  if (!ifs.good()) {
    throw runtime_error("Cannot open bench config: " + path);
  }
  json j;
  ifs >> j;
  if (j.contains("modelPath")) cfg.modelPath = j["modelPath"].get<string>();
  if (j.contains("weightConfigPath")) cfg.weightConfigPath = j["weightConfigPath"].get<string>();
  if (j.contains("mode")) cfg.mode = j["mode"].get<string>();
  if (j.contains("umaId")) cfg.umaId = j["umaId"].get<int>();
  if (j.contains("umaStars")) cfg.umaStars = j["umaStars"].get<int>();
  if (j.contains("cards") && j["cards"].is_array() && j["cards"].size() == 6)
    cfg.cards = j["cards"].get<vector<int>>();
  if (j.contains("zhongmaBlue") && j["zhongmaBlue"].is_array() && j["zhongmaBlue"].size() == 5)
    cfg.zhongmaBlue = j["zhongmaBlue"].get<vector<int>>();
  if (j.contains("zhongmaBonus") && j["zhongmaBonus"].is_array() && j["zhongmaBonus"].size() == 6)
    cfg.zhongmaBonus = j["zhongmaBonus"].get<vector<int>>();
  if (j.contains("totalGames")) cfg.totalGames = j["totalGames"].get<int>();
  if (j.contains("searchN")) cfg.searchN = j["searchN"].get<int>();
  if (j.contains("maxDepth")) cfg.maxDepth = j["maxDepth"].get<int>();
  if (j.contains("searchGroupSize")) cfg.searchGroupSize = j["searchGroupSize"].get<int>();
  if (j.contains("searchCpuct")) cfg.searchCpuct = j["searchCpuct"].get<double>();
  if (j.contains("radicalFactor")) cfg.radicalFactor = j["radicalFactor"].get<double>();
  if (j.contains("eventStrength")) cfg.eventStrength = j["eventStrength"].get<int>();
  if (j.contains("threadNum")) cfg.threadNum = j["threadNum"].get<int>();
  if (j.contains("batchSize")) cfg.batchSize = j["batchSize"].get<int>();
  if (j.contains("seed")) cfg.seed = j["seed"].get<uint64_t>();
  if (j.contains("outputJson")) cfg.outputJson = j["outputJson"].get<string>();
  return cfg;
}

struct SingleGameStat {
  int customScore = 0;
  int displayStats[5] = {0, 0, 0, 0, 0};
  int skillPt = 0;
  bool uafAllWin = false;
  bool hitTarget[5] = {false, false, false, false, false};
  bool hitAllTargets = false;
  int turnsPlayed = 0;
};

SingleGameStat extractStat(const Game& g, int turnsPlayed) {
  SingleGameStat st;
  st.customScore = g.finalScore();
  st.skillPt = g.skillPt;
  st.uafAllWin = !g.uaf_haveLose;
  st.turnsPlayed = turnsPlayed;
  bool allHit = true;
  for (int i = 0; i < 5; ++i) {
    int capped = min((int)g.fiveStatus[i], (int)g.fiveStatusLimit[i]);
    int disp = (capped > 1200) ? (1200 + (capped - 1200) / 2) : capped;
    st.displayStats[i] = disp;
    if (WeightConfig::fiveStatusTarget[i] > 0) {
      st.hitTarget[i] = (disp >= WeightConfig::fiveStatusTarget[i]);
      if (!st.hitTarget[i]) allHit = false;
    } else {
      st.hitTarget[i] = true;
    }
  }
  st.hitAllTargets = allHit;
  return st;
}

}  // namespace

void main_modelCompare() {
  try {
    BenchConfig cfg = loadBenchConfig("./benchConfig.json");
    WeightConfig::load(cfg.weightConfigPath);
    GameDatabase::loadTranslation("./db/text_data.json");
    GameDatabase::loadUmas("./db/umaDB.json");
    GameDatabase::loadDBCards("./db/cardDB.json");

    cout << "[UmaBench] mode=" << cfg.mode
         << " model=" << cfg.modelPath
         << " uma=" << cfg.umaId << "(" << cfg.umaStars << "*)"
         << " games=" << cfg.totalGames
         << " depth=" << cfg.maxDepth
         << " searchN=" << cfg.searchN
         << " seed=" << cfg.seed << endl;

    Model* modelptr = nullptr;
    unique_ptr<Model> modelOwner;
    if (!cfg.modelPath.empty()) {
      modelOwner = make_unique<Model>(cfg.modelPath, cfg.batchSize);
      modelptr = modelOwner.get();
    }

    vector<SingleGameStat> stats;
    stats.reserve(cfg.totalGames);

    auto t0 = chrono::high_resolution_clock::now();
    long long totalTurns = 0;

    if (cfg.mode == "nosearch") {
      SearchParam sp(cfg.searchN, cfg.radicalFactor);
      sp.maxDepth = TOTAL_TURN;
      Evaluator eva(modelptr, cfg.batchSize);
      int remaining = cfg.totalGames;
      int baseIdx = 0;
      while (remaining > 0) {
        int curBatch = min(remaining, cfg.batchSize);
        vector<mt19937_64> rngs(cfg.batchSize);
        vector<int> turnCounts(cfg.batchSize, 0);
        for (int i = 0; i < cfg.batchSize; ++i) {
          int gid = baseIdx + (i < curBatch ? i : 0);
          rngs[i].seed(cfg.seed + (uint64_t)gid);
          eva.gameInput[i].newGame(
              rngs[i], false, cfg.umaId, cfg.umaStars,
              cfg.cards.data(), cfg.zhongmaBlue.data(), cfg.zhongmaBonus.data());
          eva.gameInput[i].eventStrength = cfg.eventStrength;
        }
        while (true) {
          bool anyAlive = false;
          for (int i = 0; i < curBatch; ++i) {
            if (!eva.gameInput[i].isEnd()) {
              anyAlive = true;
              break;
            }
          }
          if (!anyAlive) break;
          eva.evaluateSelf(1, sp);
          for (int i = 0; i < cfg.batchSize; ++i) {
            if (!eva.gameInput[i].isEnd()) {
              eva.gameInput[i].applyTrainingAndNextTurn(rngs[i], eva.actionResults[i]);
              if (i < curBatch) turnCounts[i]++;
            }
          }
        }
        for (int i = 0; i < curBatch; ++i) {
          stats.push_back(extractStat(eva.gameInput[i], turnCounts[i]));
          totalTurns += turnCounts[i];
        }
        baseIdx += curBatch;
        remaining -= curBatch;
      }
    } else {
      SearchParam sp(cfg.searchN, 0, cfg.searchGroupSize, cfg.searchCpuct, cfg.maxDepth, cfg.radicalFactor);
      Search search(modelptr, cfg.batchSize, cfg.threadNum, sp);
      for (int gid = 0; gid < cfg.totalGames; ++gid) {
        mt19937_64 rng(cfg.seed + (uint64_t)gid);
        Game g;
        g.newGame(
            rng, false, cfg.umaId, cfg.umaStars,
            cfg.cards.data(), cfg.zhongmaBlue.data(), cfg.zhongmaBonus.data());
        g.eventStrength = cfg.eventStrength;
        int turns = 0;
        while (!g.isEnd()) {
          Action act = search.runSearch(g, rng);
          g.applyTrainingAndNextTurn(rng, act);
          turns++;
        }
        stats.push_back(extractStat(g, turns));
        totalTurns += turns;
        if ((gid + 1) % 8 == 0 || gid + 1 == cfg.totalGames) {
          cout << "[UmaBench] progress " << (gid + 1) << "/" << cfg.totalGames << endl;
        }
      }
    }

    auto t1 = chrono::high_resolution_clock::now();
    double elapsedSec = chrono::duration<double>(t1 - t0).count();

    int n = (int)stats.size();
    vector<int> scores;
    scores.reserve(n);
    double sumScore = 0.0, sumScoreSq = 0.0;
    double sumStats[5] = {0, 0, 0, 0, 0};
    double sumPt = 0.0;
    int allWinCnt = 0;
    int hitCnt[5] = {0, 0, 0, 0, 0};
    int allTargetCnt = 0;
    int bestScore = -1e9;
    int worstScore = 1e9;

    for (const auto& s : stats) {
      scores.push_back(s.customScore);
      sumScore += s.customScore;
      sumScoreSq += (double)s.customScore * (double)s.customScore;
      if (s.customScore > bestScore) bestScore = s.customScore;
      if (s.customScore < worstScore) worstScore = s.customScore;
      for (int i = 0; i < 5; ++i) {
        sumStats[i] += s.displayStats[i];
        if (s.hitTarget[i]) hitCnt[i]++;
      }
      sumPt += s.skillPt;
      if (s.uafAllWin) allWinCnt++;
      if (s.hitAllTargets) allTargetCnt++;
    }

    sort(scores.begin(), scores.end());
    double meanScore = n > 0 ? sumScore / n : 0.0;
    double varScore = n > 0 ? max(0.0, sumScoreSq / n - meanScore * meanScore) : 0.0;
    double stdScore = sqrt(varScore);
    int top10Count = max(1, n / 10);
    double top10Sum = 0.0;
    for (int i = n - top10Count; i < n; ++i) top10Sum += scores[i];
    double top10Mean = top10Sum / top10Count;
    int medianScore = n > 0 ? scores[n / 2] : 0;

    json out;
    out["mode"] = cfg.mode;
    out["modelPath"] = cfg.modelPath;
    out["umaId"] = cfg.umaId;
    out["umaStars"] = cfg.umaStars;
    out["cards"] = cfg.cards;
    out["zhongmaBlue"] = cfg.zhongmaBlue;
    out["totalGames"] = n;
    out["searchN"] = cfg.searchN;
    out["maxDepth"] = cfg.maxDepth;
    out["seed"] = cfg.seed;
    out["elapsedSec"] = elapsedSec;
    out["secPerGame"] = n > 0 ? elapsedSec / n : 0.0;
    out["msPerTurn"] = totalTurns > 0 ? (elapsedSec * 1000.0 / totalTurns) : 0.0;
    out["scoreMean"] = meanScore;
    out["scoreStd"] = stdScore;
    out["scoreMedian"] = medianScore;
    out["scoreTop10Mean"] = top10Mean;
    out["scoreMax"] = bestScore;
    out["scoreMin"] = worstScore;
    out["meanStats"] = {
        sumStats[0] / n, sumStats[1] / n, sumStats[2] / n, sumStats[3] / n, sumStats[4] / n};
    out["targetStats"] = {
        WeightConfig::fiveStatusTarget[0], WeightConfig::fiveStatusTarget[1],
        WeightConfig::fiveStatusTarget[2], WeightConfig::fiveStatusTarget[3],
        WeightConfig::fiveStatusTarget[4]};
    out["targetHitRates"] = {
        (double)hitCnt[0] / n, (double)hitCnt[1] / n, (double)hitCnt[2] / n,
        (double)hitCnt[3] / n, (double)hitCnt[4] / n};
    out["allTargetsHitRate"] = (double)allTargetCnt / n;
    out["meanSkillPt"] = sumPt / n;
    out["uafAllWinRate"] = (double)allWinCnt / n;

    ofstream ofs(cfg.outputJson);
    ofs << setw(2) << out << endl;
    ofs.close();

    cout << "[UmaBench] DONE games=" << n
         << " meanScore=" << fixed << setprecision(1) << meanScore
         << " top10=" << top10Mean
         << " pt=" << (sumPt / n)
         << " allWin=" << setprecision(1) << (100.0 * allWinCnt / n) << "%"
         << " allHit=" << (100.0 * allTargetCnt / n) << "%"
         << " elapsed=" << setprecision(2) << elapsedSec << "s" << endl;
  } catch (const exception& e) {
    cerr << "[UmaBench] ERROR: " << e.what() << endl;
    exit(1);
  }
}
