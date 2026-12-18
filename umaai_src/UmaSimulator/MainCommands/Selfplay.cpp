
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <cassert>
#include <thread>
#include <atomic>
#include <mutex>
#include <cmath>
#include <filesystem>
#include "../Selfplay/SelfplayThread.h"
#include "../GameDatabase/WeightConfig.h"
#include "windows.h"



void main_selfplay()
{
  if (!std::filesystem::exists("./db/umaDB.json"))
  {
    wchar_t buf[10240];
    GetModuleFileNameW(0, buf, 10240);
    std::filesystem::current_path(std::filesystem::path(buf).parent_path());
  }
  WeightConfig::load("./weightConfig.json");
  GameDatabase::loadUmas("./db/umaDB.json");
  GameDatabase::loadDBCards("./db/cardDB.json");
  SelfplayParam param;
  param.load("./selfplayConfig.json");
  std::filesystem::create_directories(param.exportDataDir);

  Model* modelptr = NULL;
  Model model(param.modelPath, param.batchsize);
  if (param.modelPath != "")
  {
    modelptr = &model;
  }
  std::cout << "神经网络模型路径：" << param.modelPath << std::endl;
  Model::printBackendInfo();



  std::vector<SelfplayThread> spThreads;
  std::vector<std::thread> threads;

  for (int i = 0; i < param.threadNum; i++)
    spThreads.emplace_back(param, modelptr);

  //spThreads[0].run();
  for (auto& spt : spThreads) {
    threads.emplace_back(&SelfplayThread::run, &spt);
  }

  // 等待所有线程完成
  for (auto& th : threads) {
    th.join();
  }

  std::cout << "All threads finished." << std::endl;



}
